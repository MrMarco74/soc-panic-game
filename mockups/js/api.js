/* ===================================================
   SOC-PANIC Digital Game – API & WebSocket Client
   =================================================== */

class GameAPI {
  constructor() {
    this.baseUrl = window.location.origin;
    this.ws = null;
    this.roomCode = null;
    this.playerId = null;
    this.token = null;
    this.onMessage = null;
    this._reconnectAttempts = 0;
    this._maxReconnect = 5;
    this._reconnectTimer = null;
  }

  // ── REST ────────────────────────────────────────

  async createRoom(name, role, ai_difficulty) {
    const res = await fetch(`${this.baseUrl}/api/rooms`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, role, ai_difficulty }),
    });
    if (!res.ok) throw new Error((await res.json()).detail || 'Fehler beim Erstellen');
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
    if (!res.ok) throw new Error((await res.json()).detail || 'Fehler beim Beitreten');
    const data = await res.json();
    this.roomCode = code;
    this.playerId = data.player_id;
    this.token = data.token;
    this._persist();
    return data;
  }

  async startGame() {
    const res = await fetch(
      `${this.baseUrl}/api/rooms/${this.roomCode}/start?player_id=${this.playerId}`,
      { method: 'POST' }
    );
    if (!res.ok) {
      let msg = 'Fehler beim Starten';
      try {
        const err = await res.json();
        msg = err.detail || msg;
      } catch (e) {
        msg = `HTTP ${res.status}: ${res.statusText}`;
      }
      throw new Error(msg);
    }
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

  // ── WebSocket ───────────────────────────────────

  connect(roomCode, playerId, token) {
    this.roomCode = roomCode || this.roomCode;
    this.playerId = playerId || this.playerId;
    this.token = token || this.token;

    console.log('API connect request:', { roomCode: this.roomCode, playerId: this.playerId });

    if (!this.roomCode || !this.playerId || !this.token) {
      console.error('Missing connection parameters');
      return;
    }

    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${proto}//${window.location.host}/ws/${this.roomCode}/${this.playerId}?token=${this.token}`;

    console.log('Opening WebSocket at:', wsUrl);
    this.ws = new WebSocket(wsUrl);

    this.ws.onopen = () => {
      console.log('WebSocket connected');
      this._reconnectAttempts = 0;
    };

    this.ws.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      if (this.onMessage) this.onMessage(msg);
    };

    this.ws.onclose = () => {
      console.log('WebSocket disconnected');
      this._handleDisconnect();
    };

    this.ws.onerror = (err) => {
      console.error('WebSocket error', err);
      this._handleDisconnect();
    };
  }

  send(type, data) {
    console.log('API sending:', { type, data });
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      console.error('WebSocket not connected or not open. readyState:', this.ws ? this.ws.readyState : 'no_ws');
      return;
    }
    this.ws.send(JSON.stringify({ type, data: data || {} }));
  }

  // ── Game Actions ────────────────────────────────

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
    this.send('dice_roll', {});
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
    // Alias for advancePhase — used by renderer.js during sub_phase "c"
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

  // ── Reconnection ────────────────────────────────

  _handleDisconnect() {
    if (this._reconnectAttempts >= this._maxReconnect) {
      console.error('Max reconnection attempts reached');
      return;
    }
    const delay = Math.min(1000 * Math.pow(2, this._reconnectAttempts), 30000);
    this._reconnectAttempts++;
    console.log(`Reconnecting in ${delay}ms (attempt ${this._reconnectAttempts})`);
    this._reconnectTimer = setTimeout(() => {
      this.connect();
    }, delay);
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

  clear() {
    sessionStorage.removeItem('soc_panic_session');
    this.roomCode = null;
    this.playerId = null;
    this.token = null;
    if (this.ws) this.ws.close();
    if (this._reconnectTimer) clearTimeout(this._reconnectTimer);
  }
}

window.gameAPI = new GameAPI();
