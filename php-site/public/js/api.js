/* ===================================================
   SOC-PANIC Digital Game – API Client (PHP/polling backend)

   Replaces the WebSocket transport with REST polling against
   /api/rooms/{code}/state. All public method names match the
   original WebSocket-based client so game.js/renderer_v4.js need
   no changes — only the transport underneath changed.
   =================================================== */

class GameAPI {
  constructor() {
    this.baseUrl = window.location.origin;
    this.roomCode = null;
    this.playerId = null;
    this.token = null;
    this.onMessage = null;

    this._pollTimer = null;
    this._pollIntervalMs = 1500;
    this._lastVersion = null;
    this._lastPendingActionIds = new Set();
    this._polling = false;
  }

  // ── REST: lobby ─────────────────────────────────

  async createRoom(name, role, ai_difficulty) {
    const res = await fetch(`${this.baseUrl}/api/rooms`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, role, ai_difficulty }),
    });
    if (!res.ok) throw new Error((await res.json()).error || 'Fehler beim Erstellen');
    const data = await res.json();
    this.roomCode = data.room_code;
    this.playerId = data.player_id;
    this.token = data.token;
    this._persist();
    return data;
  }

  async joinRoom(code, name, role) {
    const res = await fetch(`${this.baseUrl}/api/rooms/${code}/join`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, role }),
    });
    if (!res.ok) throw new Error((await res.json()).error || 'Fehler beim Beitreten');
    const data = await res.json();
    this.roomCode = code;
    this.playerId = data.player_id;
    this.token = data.token;
    this._persist();
    return data;
  }

  async startGame() {
    const res = await fetch(`${this.baseUrl}/api/rooms/${this.roomCode}/start`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ player_id: this.playerId }),
    });
    if (!res.ok) {
      let msg = 'Fehler beim Starten';
      try {
        const err = await res.json();
        msg = err.error || msg;
      } catch (e) {
        msg = `HTTP ${res.status}: ${res.statusText}`;
      }
      throw new Error(msg);
    }
    return await res.json();
  }

  async addBot(role, difficulty) {
    const res = await fetch(`${this.baseUrl}/api/rooms/${this.roomCode}/bot`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ role, difficulty }),
    });
    if (!res.ok) throw new Error((await res.json()).error || 'Fehler beim Hinzufügen des Bots');
    return await res.json();
  }

  async getRoom(code) {
    const c = code || this.roomCode;
    if (!c) throw new Error('No room code provided');
    const res = await fetch(`${this.baseUrl}/api/rooms/${c}`);
    if (!res.ok) throw new Error('Room not found');
    return await res.json();
  }

  async getCards(category) {
    const url = category
      ? `${this.baseUrl}/api/cards?category=${category}`
      : `${this.baseUrl}/api/cards`;
    const res = await fetch(url);
    return await res.json();
  }

  async getCyremScenarios() {
    const res = await fetch(`${this.baseUrl}/api/cyrem/scenarios`);
    return await res.json();
  }

  // ── Polling transport (replaces WebSocket) ──────

  connect(roomCode, playerId, token) {
    this.roomCode = roomCode || this.roomCode;
    this.playerId = playerId || this.playerId;
    this.token = token || this.token;

    console.log('API connect (polling) request:', { roomCode: this.roomCode, playerId: this.playerId });

    if (!this.roomCode || !this.playerId || !this.token) {
      console.error('Missing connection parameters');
      return;
    }

    this._lastVersion = null;
    this._lastPendingActionIds = new Set();
    this._startPolling();
  }

  _startPolling() {
    if (this._pollTimer) clearInterval(this._pollTimer);
    this._poll(); // immediate first poll
    this._pollTimer = setInterval(() => this._poll(), this._pollIntervalMs);
  }

  async _poll() {
    if (this._polling) return; // avoid overlapping requests if one is slow
    this._polling = true;
    try {
      const params = new URLSearchParams({ player_id: this.playerId, token: this.token });
      if (this._lastVersion !== null) params.set('since', this._lastVersion);

      const res = await fetch(`${this.baseUrl}/api/rooms/${this.roomCode}/state?${params}`);
      if (!res.ok) {
        console.error('Poll failed:', res.status);
        return;
      }
      const data = await res.json();
      if (data.unchanged) return;

      this._handleStateUpdate(data);
    } catch (e) {
      console.error('Poll error', e);
    } finally {
      this._polling = false;
    }
  }

  _handleStateUpdate(view) {
    this._lastVersion = view.version ?? this._lastVersion;
    this._diffPendingActions(view.pending_actions || []);

    if (this.onMessage) this.onMessage({ type: 'state_update', data: view });

    if (view.winner) {
      // Nach dem Spielende aendert sich serverseitig nichts mehr — ohne Stopp
      // pollt ein offen liegender Endscreen den Webspace bis zum Tab-Schluss
      // weiter. Session bleibt erhalten, ein Reload zeigt den Endscreen erneut.
      this.stopPolling();
      if (this.onMessage) {
        this.onMessage({ type: 'game_over', data: { winner: view.winner, reason: view.win_reason } });
      }
    }
  }

  /** Synthesizes the old push events (dice_needed, counter_window) from the
   *  pending_actions array so game.js doesn't need to change. */
  _diffPendingActions(pendingActions) {
    const currentIds = new Set(pendingActions.map((pa) => pa.id));
    for (const pa of pendingActions) {
      if (this._lastPendingActionIds.has(pa.id)) continue;
      if (pa.action_type === 'dice_roll' && this.onMessage) {
        this.onMessage({
          type: 'dice_needed',
          data: { card: pa.data.card, dice_player_id: pa.data.played_by },
        });
      } else if (pa.action_type === 'counter_window' && this.onMessage) {
        this.onMessage({
          type: 'counter_window',
          data: { card: pa.data.card, timeout_ms: 15000 },
        });
      }
    }
    this._lastPendingActionIds = currentIds;
  }

  async send(type, data) {
    console.log('API sending action:', { type, data });
    if (!this.roomCode || !this.playerId || !this.token) {
      console.error('Not connected — missing room/player/token');
      return false;
    }
    try {
      const res = await fetch(`${this.baseUrl}/api/rooms/${this.roomCode}/action`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action_type: type,
          player_id: this.playerId,
          token: this.token,
          data: data || {},
        }),
      });
      const view = await res.json();
      if (!res.ok) {
        if (this.onMessage) this.onMessage({ type: 'error', data: view });
        return false;
      }

      const result = view.action_result || {};
      delete view.action_result;
      this._handleStateUpdate(view);

      if (result.countered && this.onMessage) {
        this.onMessage({ type: 'counter_result', data: { countered: true, card: result.counter_card } });
      }
      if (result.card && type === 'buy_card' && this.onMessage) {
        this.onMessage({ type: 'card_drawn', data: { card: result.card } });
      }
      if (type === 'play_card' && result.card && this.onMessage) {
        // send() laeuft ausschliesslich fuer eigene Aktionen. Ohne
        // player_name/player_role stand in der Meldung "undefined spielt ..."
        // und die eigene Karte wurde als gegnerischer Angriff angekuendigt,
        // weil der Rollenvergleich gegen undefined lief.
        const me = view.my_player || {};
        this.onMessage({
          type: 'card_played',
          data: {
            card: result.card,
            effects: result.effects || [],
            is_hostile: result.is_hostile || false,
            player_name: me.name,
            player_role: me.role,
          },
        });
      }
      if (type === 'dice_roll' && this.onMessage && result.effect_text !== undefined) {
        this.onMessage({ type: 'dice_result', data: result });
      }
      if (type === 'pause' && this.onMessage) {
        this.onMessage({ type: 'game_paused', data: {} });
      }
      if (type === 'resume' && this.onMessage) {
        this.onMessage({ type: 'game_resumed', data: {} });
      }
      // Erfolgssignal fuer Aufrufer, die einen Button zuruecksetzen muessen
      // (siehe Wuerfel-Handler in renderer_v4.js).
      return true;
    } catch (e) {
      console.error('Action send failed', e);
      return false;
    }
  }

  // ── Game Actions (unchanged public surface) ─────

  chooseTarget(targetId) {
    this.send('choose_target', { target_card_id: targetId });
  }

  buyCard(category) {
    this.send('buy_card', { category });
  }

  playCard(cardInstanceId) {
    this.send('play_card', { card_instance_id: cardInstanceId });
  }

  playCardFacedown(cardInstanceId) {
    this.send('play_card_facedown', { card_instance_id: cardInstanceId });
  }

  activateFacedownCard(cardInstanceId) {
    this.send('activate_facedown', { card_instance_id: cardInstanceId });
  }

  resolveDice() {
    window.rollingDice = true;
    return this.send('dice_roll', {});
  }

  advanceStage() {
    this.send('advance_stage', {});
  }

  counter(cardInstanceId) {
    this.send('counter', { card_instance_id: cardInstanceId });
  }

  declineCounter() {
    this.send('decline_counter', {});
  }

  passTurn() {
    this.advancePhase();
  }

  useEmergencyCredit() {
    this.send('use_emergency_credit', {});
  }

  advancePhase() {
    this.send('advance_phase', {});
  }

  discard(cardInstanceIds) {
    this.send('discard', { card_instance_ids: cardInstanceIds });
  }

  selectScenario(scenarioId) {
    this.send('cyrem_select', { scenario_id: scenarioId });
  }

  cyremInject(text) {
    this.send('cyrem_inject', { text });
  }

  cyremEvalToggle(key, value) {
    this.send('cyrem_eval_toggle', { key, value });
  }

  cyremNotes(text) {
    this.send('cyrem_notes', { text });
  }

  ready() {
    this.send('ready', {});
  }

  spectatorFollow(side) {
    this.send('spectator_follow', { side });
  }

  endGame() {
    this.send('end_game', {});
  }

  pause() {
    this.send('pause', {});
  }

  resume() {
    this.send('resume', {});
  }

  // ── Session Persistence ─────────────────────────

  _persist() {
    try {
      sessionStorage.setItem('soc_panic_session', JSON.stringify({
        roomCode: this.roomCode,
        playerId: this.playerId,
        token: this.token,
      }));
    } catch (e) { /* ignore */ }
  }

  restore() {
    try {
      const data = JSON.parse(sessionStorage.getItem('soc_panic_session'));
      if (data) {
        this.roomCode = data.roomCode;
        this.playerId = data.playerId;
        this.token = data.token;
        return true;
      }
    } catch (e) { /* ignore */ }
    return false;
  }

  stopPolling() {
    if (this._pollTimer) clearInterval(this._pollTimer);
    this._pollTimer = null;
  }

  clear() {
    sessionStorage.removeItem('soc_panic_session');
    this.roomCode = null;
    this.playerId = null;
    this.token = null;
    if (this._pollTimer) clearInterval(this._pollTimer);
    this._pollTimer = null;
  }
}

window.gameAPI = new GameAPI();
