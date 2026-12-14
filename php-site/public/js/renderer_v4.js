/* ===================================================
   SOC-PANIC Digital Game – Dynamic UI Renderer
   =================================================== */

// Muss zu Config::MAX_BUYS_PER_ROUND passen (php-site/src/Config.php).
const MAX_KAEUFE_PRO_RUNDE = 3;
// Muss zu Config::HAND_LIMIT passen.
const HANDLIMIT = 7;

const STRINGS = {
  phases: {
    BUDGET: { icon: '&#128176;', text: 'Punkte erhalten! Handblatt auf 5 Karten aufgefüllt. Nutze den Shop für weitere Karten.', title: 'Einkommen' },
    SHOP:   { icon: '&#128722;', text: 'Rüste dich aus! Kaufe zusätzliche Karten (max. 7 auf der Hand möglich).', title: 'Karten kaufen', description: 'Tippe auf eine Kategorie im Shop, um eine Karte zu deiner Hand hinzuzufügen.' },
    ACTION: { icon: '&#9889;',   text: 'Aktionsphase: Karten spielen oder Effekte aktivieren.', title: 'Karte spielen', description: 'Tippe auf eine Handkarte und wähle «Karte spielen» oder «Verdeckt legen».' },
    CLEANUP:{ icon: '&#128465;', text: 'Aufräumen: Du darfst maximal 7 Karten behalten.', title: 'Aufräumen', description: 'Wähle überschüssige Karten aus und tippe auf «Abwerfen».' },
  },
  actions: {
    soc_hidden: { icon: '&#128737;', title: 'Zug: SOC – Verdeckt legen', text: 'Lege deine Verteidigungskarten verdeckt ab. Tippe auf eine Handkarte und wähle «Verdeckt legen».', wait: 'Zug: SOC legt verdeckt', wait_text: 'Das SOC-Team legt Verteidigungskarten verdeckt ab. Warte auf deinen Zug.' },
    apt_attack: { icon: '&#128128;', title: 'Zug: APT – Angriff', text: 'Spiele deine Angriffskarten! Tippe auf eine Handkarte und wähle «Karte spielen».', wait: 'Zug: APT greift an', wait_text: 'Das APT-Team spielt Angriffskarten. Warte auf deinen Gegenzug.' },
    soc_react:  { icon: '&#128737;', title: 'Zug: SOC – Reaktion', text: 'Reagiere auf den Angriff! Aktiviere verdeckte Karten oder spiele Handkarten.', wait: 'Zug: SOC reagiert', wait_text: 'Das SOC-Team reagiert auf deinen Angriff. Warte auf die Auflösung.' },
    resolve:    { icon: '&#9889;',  title: 'Auflösung', text: 'Effekte werden aufgelöst.' },
  },
  buttons: {
    ready: 'Bereit!',
    ready_wait: 'Bereit! (warte auf andere...)',
    waiting_start: 'Das Spiel startet, wenn alle bereit sind.',
    next_phase: 'Nächste Phase &#9654;',
    end_game: 'Spiel beenden',
    confirm_end: 'Spiel wirklich beenden?',
    pass_turn: 'Mache nichts (Passen)',
    roll_dice: 'Würfeln',
    rolling: 'Wird geworfen...',
    play_card: 'Karte spielen',
    play_facedown: 'Verdeckt legen (Phase 3a)',
    activate: 'Aktivieren',
    discard_select: 'Auswählen zum Abwerfen',
    confirm_discard: 'Ausgewählte Karten abwerfen',
  },
  shop: {
    title: 'Shop – Karten kaufen',
    defense: 'Defense',
    tools: 'Tools',
    apt_tools: 'APT Tools',
    insider: 'Insider/Bug',
    events: 'Events',
    management: 'Management',
  },
  panels: {
    hand: 'Handkarten',
    discard_warning: ' — Abwerfen!',
    active_effects: 'Aktive Effekte',
    active_modifiers: 'Aktive Modifikatoren',
    target: 'Ziel wählen',
    synergy: 'Synergie-Kette',
    log: 'Spielprotokoll',
    scenario: 'Szenario wählen',
    notes: 'Notizen',
    active_scenario: 'Aktives Szenario',
  },
  endscreen: {
    major_breach: 'MAJOR BREACH',
    containment: 'CONTAINMENT',
    stats: 'Spielstatistiken',
    rounds: 'Runden gespielt',
    new_game: 'Neues Spiel',
  },
  log_keywords: {
    buy: ['kauft', 'gekauft'],
    play: ['spielt', 'setzt', 'Synergie', 'verliert', 'gewinnt', 'aktiviert'],
    counter: ['kontert', 'Konter', 'Schadensreduktion', 'Immunität'],
    ignore: ['Phase gestartet', 'Phase beginnt', 'Phase beendet'],
    budget: 'Budget',
  },
  notifications: {
    play_card: 'spielt eine Karte!',
    dismiss: 'Gelesen',
    dice_result: 'Ergebnis!',
    dice_roll_req: 'Wurf erforderlich!',
    rolling_dice: 'Würfel werfen!',
    roll_now: 'Würfeln!',
    opponent_rolling: 'Gegner würfelt...',
  },
  effects: {
    soc_damage: 'SOC verliert {amount} Punkte',
    soc_gain: 'SOC gewinnt {amount} Punkte',
    point_change: '{target} {sign}{amount} Punkte',
    synergy_bonus: 'Synergie-Bonus: +{amount}',
    cost_mod: 'Kostenmodifikator: x{factor}',
    dice_req: 'Würfelwurf erforderlich',
    negated: '❌ Effekt negiert!',
    prevented: '🚫 Karte verhindert!',
    negate_next: '⚡ Nächste {card_type}-Karte wird negiert',
    damage_red: '🛡️ Schadensreduktion: {value}',
    damage_imm: '🛡️ Nächster Angriff: kein Punktverlust',
    prevent_card: '🚫 Verhindert nächste {card_type}-Karte',
    reveal: '🔍 Karte aufgedeckt!',
    extra_play: '⏩ Extra-Zug!',
    skip_turn: '⏸️ {target} muss aussetzen',
    discard: '🗑️ {target} wirft {card_type}-Karte ab',
    draw: '🃏 {count} Karte(n) gezogen',
    peek: '👁️ Oberste {deck}-Karte angesehen',
    remove: '✖ {count} {card_type}-Karte(n) entfernt',
    damage_bonus: '💥 +{amount} Bonusschaden',
    stage_advance: '⬆️ Stage {stage} erreichbar',
  }
};

/**
 * SoundManager handles loading and playing game audio.
 */
class SoundManager {
  constructor() {
    this.muted = localStorage.getItem('soc_panic_muted') === 'true';
    this.volume = 0.5;
    this.sounds = {};
    this.initialized = false;
    this.lobbyMusic = null;
    this._lobbyMusicPlaying = false;
    this.manifest = {
      // UI
      'click':        'audio/EPIDEMIC/click.ogg',
      'draw':         'audio/EPIDEMIC/draw.ogg',
      'notification': 'audio/EPIDEMIC/notification.ogg',
      // GAME
      'buy':          'audio/EPIDEMIC/buy.ogg',
      'play':         'audio/EPIDEMIC/play.ogg',
      'phase':        'audio/EPIDEMIC/phase.ogg',
      'dice_roll':    'audio/EPIDEMIC/dice_roll.ogg',
      'dice_pos':     'audio/EPIDEMIC/dice_pos.ogg',
      'dice_neg':     'audio/EPIDEMIC/dice_neg.ogg',
      'discard':      'audio/EPIDEMIC/discard.ogg',
      // EFFECTS
      'damage':       'audio/EPIDEMIC/damage.ogg',
      'gain':         'audio/EPIDEMIC/gain.ogg',
      'counter':      'audio/EPIDEMIC/counter.ogg',
      'blocked':      'audio/EPIDEMIC/blocked.ogg',
      'synergy':      'audio/EPIDEMIC/synergy.ogg',
      // WIN/LOSE
      'game_won':     'audio/EPIDEMIC/game_won.ogg',
      'game_lost':    'audio/EPIDEMIC/game_lost.ogg',
    };
  }

  init() {
    if (this.initialized) return;

    // Create audio elements for each sound effect
    for (const [key, path] of Object.entries(this.manifest)) {
      const audio = new Audio(path);
      audio.volume = this.volume;
      this.sounds[key] = audio;
    }

    // Lobby background music (looping, lower volume)
    this.lobbyMusic = new Audio('audio/EPIDEMIC/lobby_sound.ogg');
    this.lobbyMusic.loop = true;
    this.lobbyMusic.volume = 0.7 * this.volume;

    this.initialized = true;
    console.log('SoundManager initialized');
  }

  play(key) {
    if (this.muted || !this.initialized) return;
    const sound = this.sounds[key];
    if (sound) {
      // Clone for overlapping plays of same sound
      const clone = sound.cloneNode();
      clone.volume = this.volume;
      clone.play().catch(e => console.warn('Audio play failed:', e));
    }
  }

  startLobbyMusic() {
    if (!this.initialized || this._lobbyMusicPlaying) return;
    this._lobbyMusicPlaying = true;
    if (!this.muted && this.lobbyMusic) {
      this.lobbyMusic.currentTime = 0;
      this.lobbyMusic.play().catch(() => {});
    }
  }

  stopLobbyMusic() {
    this._lobbyMusicPlaying = false;
    if (this.lobbyMusic) {
      this.lobbyMusic.pause();
      this.lobbyMusic.currentTime = 0;
    }
  }

  toggleMute() {
    this.muted = !this.muted;
    localStorage.setItem('soc_panic_muted', this.muted);
    if (this.lobbyMusic) {
      if (this.muted) {
        this.lobbyMusic.pause();
      } else if (this._lobbyMusicPlaying) {
        this.lobbyMusic.play().catch(() => {});
      }
    }
    return this.muted;
  }
}

const gameSounds = new SoundManager();
window.gameSounds = gameSounds;

class GameRenderer {
  constructor() {
    this.panelStates = {
      'shop-panel': true // default collapsed
    };
    // Kopfbereich (Infokarte + Statuskarte) eingeklappt? Auf kleinen Schirmen
    // fressen beide zusammen ueber die halbe Hoehe, bevor die erste Karte
    // sichtbar wird. Die Wahl gilt pro Geraet und ueberlebt den Reload.
    this.headerCollapsed = localStorage.getItem('soc_panic_header_collapsed') === 'true';
    this._currentView = null;
    this.autoFollow = false;
    // Timer State (persistent)
    this.timerSeconds = 180;
    this.timerRunning = false;
    this.timerInterval = null;
    this.drawQueue = [];
    this.isDrawing = false;
    this._forceHandRerender = false;
    this._initModalScrollLock();
    this._initEscapeToClose();
    this.introShown = false;
    this.isIntroActive = false;
    this.isIncomeActive = false;
    this.pendingIncomeState = null;
    this.pendingRevelation = new Set();
  }

  togglePanel(id) {
    this.panelStates[id] = !this.panelStates[id];
    const el = document.getElementById(id);
    if (el) {
      el.classList.toggle('collapsed', this.panelStates[id]);
    }
  }

  renderState(state) {
    if (!state) return;

    this._updateDocumentTitle(state);

    // Initialize sound manager on first state update (user interaction)
    gameSounds.init();

    console.log('[INTRO] renderState called | phase=' + state.phase + ' round=' + state.round_number + ' status=' + state.status + ' | introShown=' + this.introShown + ' isIntroActive=' + this.isIntroActive + ' isIncomeActive=' + this.isIncomeActive + ' lastState=' + (this.lastState ? this.lastState.phase + '/r' + this.lastState.round_number : 'null') + ' drawQueue=' + this.drawQueue.length);

    if (!this.introShown && state.round_number === 1 && state.phase === 'BUDGET') {
        console.log('[INTRO] --> TRIGGERING renderInitialHandNotification');
        this.introShown = true;
        this.isIntroActive = true;
        gameSounds.play('phase');
        this.pendingIncomeState = state;
        this.renderInitialHandNotification();
    } else if (this.isIntroActive && !this.lastState) {
        // Safety for reconnect: first render but not Round 1 BUDGET → clear block
        console.log('[INTRO] --> safety fallback: clearing isIntroActive (reconnect)');
        this.isIntroActive = false;
        if (!this.isDrawing) this._processDrawQueue();
    } else {
        console.log('[INTRO] --> no intro branch taken');
    }

    // Sound Logic: Detect changes from previous state
    if (this.lastState) {
      // Phase changed
      if (this.lastState.phase !== state.phase) {
        gameSounds.play('phase');
        // On any phase transition, cards are now part of the hand — stop hiding them
        if (this.pendingRevelation.size > 0) {
          this.pendingRevelation.clear();
          this.drawQueue = [];
          this.isDrawing = false;
        }
        if (state.phase === 'BUDGET') {
          this.pendingIncomeState = state;
          if (!this.isIntroActive) {
             this.renderIncomeOverlay(state);
          }
        }
      }
      
      // Points changed (Damage vs Gain)
      const prevPoints = this.lastState.my_player ? this.lastState.my_player.points : 0;
      const currPoints = state.my_player ? state.my_player.points : 0;
      if (currPoints < prevPoints) {
        gameSounds.play('damage');
        const diff = prevPoints - currPoints;
        if (diff >= 5) {
          this._triggerScreenShake();
        }
      } else if (currPoints > prevPoints) {
        gameSounds.play('gain');
      }

      // Check for synergy in log
      const prevLogLen = this.lastState.log ? this.lastState.log.length : 0;
      const currLog = state.log || [];
      if (currLog.length > prevLogLen) {
        const lastEntry = currLog[currLog.length - 1];
        if (lastEntry && lastEntry.message && lastEntry.message.includes('Synergie')) {
          gameSounds.play('synergy');
        }
      }

      // Check for card draws
      const prevHand = this.lastState.my_player ? this.lastState.my_player.hand_count : 0;
      const currHand = state.my_player ? state.my_player.hand_count : 0;
      if (currHand > prevHand && state.phase !== 'SHOP') { // Skip shop (already has buy sound)
        gameSounds.play('draw');
      }
    }

    this.currentState = state;
    this.prevState = this.lastState;  // Keep reference to previous state for render methods
    this.lastState = JSON.parse(JSON.stringify(state)); // Deep copy for next compare

    if (state.status === 'LOBBY') {
      gameSounds.startLobbyMusic();
      this.renderLobby(state);
      this._initListeners(state);
      return;
    }

    // Handle LOADING state (game_state not yet loaded on server)
    if (state.phase === 'LOADING') {
      gameSounds.stopLobbyMusic();
      const c = document.getElementById('game-container') || document.body;
      c.innerHTML = `<div style="display:flex;align-items:center;justify-content:center;height:80vh;color:#aaa;font-size:1.2rem;">Spiel wird geladen…</div>`;
      return;
    }

    // Stop lobby music once we leave the lobby
    gameSounds.stopLobbyMusic();

    if (state.phase === 'GAME_OVER') {
      this.renderEndscreen(state);
      return;
    }

    const role = state.my_player ? state.my_player.role : 'SOC';

    // Spectator mode: delegate to appropriate view with read-only overlay
    if (state.is_spectator || role === 'SPECTATOR') {
      this.renderSpectator(state);
      return;
    }

    const switched = state.my_player ? state.my_player.switched_to_apt : false;
    const effectiveRole = switched ? 'APT' : role;

    if (effectiveRole === 'SOC') this.renderSOC(state);
    else if (effectiveRole === 'APT') this.renderAPT(state);
    else if (role === 'GM') this.renderGM(state);
    else if (role === 'CYREM') this.renderCYREM(state);

    this._updatePhaseTimer(state, role);
    this._updateActiveTurnHighlight(state, role);
  }

  _updateActiveTurnHighlight(state, role) {
    const isSOC = role === 'SOC';
    const subPhase = (state.stats || {}).sub_phase;
    let isMyTurn = false;

    if (state.phase === 'ACTION') {
      if (subPhase === 'a' && isSOC) isMyTurn = true;
      if (subPhase === 'b' && !isSOC) isMyTurn = true;
      if (subPhase === 'c' && isSOC) isMyTurn = true;
    } else if (state.phase === 'SHOP' || state.phase === 'BUDGET') {
      isMyTurn = true;
    }

    const header = document.querySelector('.status-header');
    if (header) {
      header.classList.toggle('status-header--active', isMyTurn);
      const indicator = header.querySelector('.turn-indicator');
      if (indicator) {
        indicator.classList.toggle('turn-indicator--active', isMyTurn);
        
        // Update turn text dynamically if not re-rendering whole header
        let turnText = 'Gleichzeitig';
        if (state.phase === 'ACTION') {
          if (subPhase === 'a') turnText = 'Am Zug: SOC Team (Verdeckt)';
          else if (subPhase === 'b') turnText = 'Am Zug: APT Team (Angriff)';
          else if (subPhase === 'c') turnText = 'Am Zug: SOC Team (Reaktion)';
          else if (subPhase === 'd') turnText = 'Auflösung';
        } else if (state.phase === 'SHOP') {
          turnText = 'Shop Phase (Alle)';
        }
        indicator.textContent = turnText;
      }
    }
  }

  _updatePhaseTimer(state, role) {
    const pill = document.getElementById('phase-timer-pill');
    const display = document.getElementById('val-phase-timer');
    if (!pill || !display) return;

    const phase = state.phase;
    const subPhase = (state.stats || {}).sub_phase;
    const phaseKey = `${phase}_${subPhase || ''}`;

    // Show timer only in active phases
    const showTimer = ['SHOP', 'ACTION'].includes(phase);
    pill.style.display = showTimer ? 'flex' : 'none';

    if (!showTimer) {
      if (this._phaseInterval) clearInterval(this._phaseInterval);
      this._currentPhaseKey = null;
      return;
    }

    // Reset timer if phase changed
    if (this._currentPhaseKey !== phaseKey) {
      this._currentPhaseKey = phaseKey;
      this._phaseSeconds = 30; // Default 30s timeout
      if (this._phaseInterval) clearInterval(this._phaseInterval);
      
      this._phaseInterval = setInterval(() => {
        if (this._phaseSeconds > 0) {
          this._phaseSeconds--;
          display.textContent = this._phaseSeconds + 's';
          pill.style.borderColor = this._phaseSeconds <= 10 ? 'rgba(255,68,68,0.8)' : 'rgba(255,255,255,0.2)';
          if (this._phaseSeconds <= 5) {
            pill.classList.add('timer-warning-pulse');
          } else {
            pill.classList.remove('timer-warning-pulse');
          }
        } else {
          display.textContent = '0s';
          pill.classList.remove('timer-warning-pulse');
          clearInterval(this._phaseInterval);
        }
      }, 1000);
      display.textContent = this._phaseSeconds + 's';
      pill.style.borderColor = 'rgba(255,255,255,0.2)';
      pill.classList.remove('timer-warning-pulse');
    }
  }

  // ── LOBBY ──────────────────────────────────────

  renderLobby(state) {
    const inner = document.querySelector('.inner--lobby');
    if (!inner) return;

    const players = state.players || [];
    const myId = state.my_player ? state.my_player.id : null;
    const me = players.find(p => p.id === myId);

    // 1. CLEANUP: Hide everything related to the Wizard/Join flow
    const wizard = document.getElementById('lobby-wizard');
    if (wizard) wizard.style.display = 'none';
    
    const joinPanel = document.getElementById('lobby-join');
    if (joinPanel) joinPanel.style.display = 'none';

    // 2. SHOW WAITING ROOM
    const waitingRoom = document.getElementById('lobby-waiting');
    if (waitingRoom) {
        waitingRoom.classList.remove('hidden');
        waitingRoom.style.display = 'block';
        
        const codeVal = document.getElementById('val-lobby-code');
        if (codeVal) codeVal.textContent = state.room_code || '------';

        // Update player count
        const countEl = document.getElementById('player-count');
        if (countEl) countEl.textContent = players.length;

        // Start Game Button (only for host, or if enough players)
        const startBtn = document.getElementById('btn-lobby-start-game');
        if (startBtn) {
            if (players.length >= 1) {
                startBtn.classList.remove('hidden');
                
                const iAmReady = me ? me.ready : false;
                if (iAmReady) {
                    startBtn.textContent = 'Bereit! Warten...';
                    startBtn.classList.add('phase-btn--soc'); // green-ish
                    startBtn.disabled = true;
                } else {
                    startBtn.textContent = 'Mission jetzt starten';
                    startBtn.classList.remove('phase-btn--soc');
                    startBtn.disabled = false;
                }
            }
        }
    }

    // 3. RENDER PLAYER LIST
    const playerArea = document.getElementById('player-list');
    if (playerArea) {
        playerArea.innerHTML = players.map(p => {
            const readyIcon = p.ready ? ' \u2705' : ' \u23F3';
            const roleClass = p.role.toLowerCase();
            return `
                <div class="player-entry" style="display: flex; justify-content: space-between; align-items: center; background: rgba(255,255,255,0.05); margin-bottom: 8px; padding: 12px; border-radius: 8px; border-left: 4px solid var(--role-${roleClass}-color, #00ffff);">
                    <div style="display: flex; flex-direction: column;">
                        <span style="font-weight: 700; font-size: 0.95rem;">${this._esc(p.name)}</span>
                        <span style="font-size: 0.75rem; opacity: 0.6; text-transform: uppercase;">${p.role}</span>
                    </div>
                    <div style="font-size: 1.2rem;">${readyIcon}</div>
                </div>
            `;
        }).join('');
    }
  }

  // ── SPECTATOR VIEW ─────────────────────────────

  renderSpectator(state) {
    const followSide = state.spectator_follow || 'GLOBAL';

    // Auto-Follow Logic
    if (this.autoFollow) {
        const activeSide = this._getActiveSide(state);
        // Only switch if it's a specific team turn and not already watching them
        if (activeSide && activeSide !== 'GLOBAL' && activeSide !== followSide) {
            console.log("Auto-Following side:", activeSide);
            if (window.gameAPI) {
                window.gameAPI.spectatorFollow(activeSide);
            }
        }
    }

    // Delegate rendering to the appropriate role view
    if (followSide === 'SOC') {
      this.renderSOC(state);
    } else if (followSide === 'APT') {
      this.renderAPT(state);
    } else {
      // GLOBAL = GM-level view
      this.renderGM(state);
    }

    // Post-process: add spectator class and inject view switcher
    const inner = document.querySelector('.inner');
    if (!inner) return;
    inner.classList.add('spectator-mode');

    // Inject floating view-switcher bar at top
    const existingSwitcher = inner.querySelector('.spectator-switcher');
    if (!existingSwitcher) {
      const switcher = document.createElement('div');
      switcher.className = 'spectator-switcher';
      switcher.innerHTML = `
        <span class="spectator-switcher-label">&#128065; Perspektive:</span>
        <button class="spectator-btn${followSide === 'GLOBAL' ? ' active' : ''}" data-side="GLOBAL">Global</button>
        <button class="spectator-btn${followSide === 'SOC' ? ' active' : ''}" data-side="SOC">SOC</button>
        <button class="spectator-btn${followSide === 'APT' ? ' active' : ''}" data-side="APT">APT</button>
      `;
      inner.insertBefore(switcher, inner.firstChild);

      // Wire up buttons
      switcher.querySelectorAll('.spectator-btn').forEach(btn => {
        btn.addEventListener('click', () => {
          const side = btn.dataset.side;
          if (window.gameAPI) {
            window.gameAPI.spectatorFollow(side);
          }
        });
      });
    } else {
      // Update active button state even if it already exists
      existingSwitcher.querySelectorAll('.spectator-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.side === followSide);
      });
    }

    // Ensure auto-follow toggle is wired up if it exists in the header
    const toggle = document.getElementById('auto-follow-toggle');
    if (toggle) {
      // Remove old listeners to avoid duplicates
      const newToggle = toggle.cloneNode(true);
      toggle.parentNode.replaceChild(newToggle, toggle);
      newToggle.addEventListener('change', (e) => {
        this.autoFollow = e.target.checked;
        console.log("Auto-Follow toggled:", this.autoFollow);
      });
    }
  }

  _getActiveSide(state) {
    if (!state) return null;
    const phase = state.phase;
    const subPhase = (state.stats || {}).sub_phase;

    if (phase === 'SETUP') return 'APT'; // APT selects target
    if (phase === 'ACTION') {
      if (subPhase === 'a' || subPhase === 'c') return 'SOC';
      if (subPhase === 'b') return 'APT';
    }
    // For BUDGET, SHOP, CLEANUP it's often simultaneous or global view is better
    return null;
  }

  // ── SOC PLAYER VIEW ────────────────────────────

  renderSOC(state) {
    const inner = document.querySelector('.inner');
    if (!inner) return;
    inner.className = 'inner';

    const my = state.my_player;

    // Check if we need a full re-render (phase change or first render)
    const isFirstRender = !this.prevState;
    const isPhaseChange = this.prevState && this.prevState.phase !== state.phase;
    const isPerspectiveChange = this.prevState && (this.prevState.spectator_follow !== state.spectator_follow);
    // Der Wechsel der ACTION-Unterphase (a/b/c) aendert, wer am Zug ist. Das
    // .wait-overlay steckt im Status-Header und wird von _incrementalUpdate
    // nicht angefasst — ohne Voll-Render bliebe ein veraltetes, unscharfes
    // Overlay ueber dem "Weiter"-Button haengen.
    const isSubPhaseChange = this.prevState &&
      ((this.prevState.stats || {}).sub_phase !== (state.stats || {}).sub_phase);
    const isBigChange = isFirstRender || isPhaseChange || isPerspectiveChange || isSubPhaseChange;

    if (isBigChange) {
      // SETUP phase: SOC waits while APT chooses target
      if (state.phase === 'SETUP') {
        inner.innerHTML = `
          ${this.renderStatusHeader(state, 'soc')}
          <div class="setup-waiting">
            <div class="setup-waiting-icon">&#9203;</div>
            <div class="setup-waiting-text">APT wählt ein Ziel… Bitte warten.</div>
            <div class="setup-waiting-sub">Das Spiel beginnt, sobald das APT-Team ein Ziel gewählt hat.</div>
          </div>
          <h2 class="section-title">${STRINGS.panels.hand} (${my.hand.length}/7)</h2>
          <div class="hand-disabled">
            <div class="mini-grid" id="hand-grid">${my.hand.map(c => {
              const prevHand = (this.prevState && this.prevState.my_player) ? (this.prevState.my_player.hand || []) : [];
              const isNew = !prevHand.some(pc => pc.instance_id === c.instance_id);
              return this.renderMiniCard(c, isNew);
            }).join('')}</div>
          </div>
        `;
        return;
      }

      // EVENT phase: show only the event card prominently
      if (state.phase === 'EVENT') {
        inner.innerHTML = `
          ${this.renderStatusHeader(state, 'soc')}
          ${this.renderPhaseBar(state.phase, 'soc', state)}
          <div id="event-area-container">${this._renderEventArea(state)}</div>
          ${this._renderAdvanceButton(state)}
        `;
        window.lastState = state;
        return;
      }

      inner.innerHTML = `
        ${this.renderStatusHeader(state, 'soc')}
        <div id="income-container">${this._renderIncomeBreakdown(state, 'soc')}</div>
        <div id="facedown-container">${this._renderFacedownCards(state)}</div>
        <div id="played-cards-container">${this._renderPlayedCards(state)}</div>
        ${(state.phase === 'SHOP' || state.phase === 'BUDGET') ? `<div id="shop-container">${this.renderShop('SOC', my.points, state.cost_multiplier, state.phase, this._kaeufeUebrig(state), this._kaufBlockGrund(state))}</div>` : ''}
        <h2 class="section-title">${STRINGS.panels.hand}${my.hand.length > 7 ? ' <span style="color:#ff4444;">' + STRINGS.panels.discard_warning + '</span>' : ''}</h2>
        <div id="hand-container">${this._renderHandWithDiscard(my.hand, my.hand.length > 7)}</div>
        <div id="effects-container">${this.renderEffectsList(my.active_effects, 'soc', STRINGS.panels.active_effects)}</div>
        <div id="defenses-container">${this._renderActiveDefenses(state, 'soc')}</div>
        <div id="action-buttons-container">${this._renderActionButtons(state, 'soc')}</div>
        <div id="advance-button-container">${this._renderAdvanceButton(state)}</div>
        <div id="full-cards" style="display:none;">${this._fullCardTemplates(state)}</div>
      `;
    } else {
      // Small/Incremental update - just update values if containers exist
      this._incrementalUpdate(state, 'soc');
    }

    window.lastState = state;
    this._initOverlayListeners(state.phase, my.points);
    this.checkTurnNotification(state);
    this.checkDefenseNotification(state);
    this._triggerRoundSummary(state, (state.my_player && state.my_player.role === 'APT') ? 'apt' : 'soc');
  }

  // ── APT PLAYER VIEW ────────────────────────────

  renderAPT(state) {
    const inner = document.querySelector('.inner');
    if (!inner) return;
    inner.className = 'inner';

    const my = state.my_player;

    // Target choice screen
    if (state.apt_target_choices && state.apt_target_choices.length > 0) {
      inner.innerHTML = `
        ${this.renderStatusHeader(state, 'apt')}
        <h2 class="section-title">Ziel wahlen</h2>
        <div class="scenario-grid">
          ${state.apt_target_choices.map(t => `
            <div class="scenario-card" data-target-id="${t.id}" onclick="window.gameAPI.chooseTarget('${t.id}')">
              <div class="scenario-card-title">${this._esc(t.title)}</div>
              <div class="scenario-card-desc">${(t.text || []).slice(0, 3).join('<br>')}</div>
              <span class="scenario-card-badge scenario-card-badge--complex">${t.footer || ''}</span>
            </div>
          `).join('')}
        </div>
      `;
      return;
    }

    // Check if we need a full re-render (phase change or first render)
    const isFirstRender = !this.prevState;
    const isPhaseChange = this.prevState && this.prevState.phase !== state.phase;
    const isPerspectiveChange = this.prevState && (this.prevState.spectator_follow !== state.spectator_follow);
    // Der Wechsel der ACTION-Unterphase (a/b/c) aendert, wer am Zug ist. Das
    // .wait-overlay steckt im Status-Header und wird von _incrementalUpdate
    // nicht angefasst — ohne Voll-Render bliebe ein veraltetes, unscharfes
    // Overlay ueber dem "Weiter"-Button haengen.
    const isSubPhaseChange = this.prevState &&
      ((this.prevState.stats || {}).sub_phase !== (state.stats || {}).sub_phase);
    const isBigChange = isFirstRender || isPhaseChange || isPerspectiveChange || isSubPhaseChange;

    if (isBigChange) {
      // EVENT phase: show only the event card prominently
      if (state.phase === 'EVENT') {
        inner.innerHTML = `
          ${this.renderStatusHeader(state, 'apt')}
          ${this.renderPhaseBar(state.phase, 'apt', state)}
          <div id="event-area-container">${this._renderEventArea(state)}</div>
          ${this._renderAdvanceButton(state)}
        `;
        window.lastState = state;
        return;
      }

      inner.innerHTML = `
        ${this.renderStatusHeader(state, 'apt')}
        <div id="income-container">${this._renderIncomeBreakdown(state, 'apt')}</div>
        <div id="played-cards-container">${this._renderPlayedCards(state)}</div>
        ${(state.phase === 'SHOP' || state.phase === 'BUDGET') ? `<div id="shop-container">${this.renderShop('APT', my.points, state.cost_multiplier, state.phase, this._kaeufeUebrig(state), this._kaufBlockGrund(state))}</div>` : ''}
        <h2 class="section-title">${STRINGS.panels.hand}${my.hand.length > 7 ? ' <span style="color:#ff4444;">' + STRINGS.panels.discard_warning + '</span>' : ''}</h2>
        <div id="hand-container">${this._renderHandWithDiscard(my.hand, my.hand.length > 7)}</div>
        <div id="effects-container">${this.renderEffectsList(my.active_effects, 'apt', STRINGS.panels.active_effects)}</div>
        <div id="defenses-container">${this._renderActiveDefenses(state, 'apt')}</div>
        <div id="advance-button-container">${this._renderAdvanceButton(state)}</div>
        <div id="full-cards" style="display:none;">${this._fullCardTemplates(state)}</div>
      `;
    } else {
      // Small/Incremental update
      this._incrementalUpdate(state, 'apt');
    }

    window.lastState = state;
    this._initOverlayListeners(state.phase, my.points);
    this.checkTurnNotification(state);
    this.checkDefenseNotification(state);
    this._triggerRoundSummary(state, (state.my_player && state.my_player.role === 'APT') ? 'apt' : 'soc');
  }

  /** Haelt Warte-Overlay, Zug-Anzeige und "Weiter"-Button im inkrementellen
   *  Render-Pfad mit dem tatsaechlichen Zugstatus in Sync. */
  _syncTurnChrome(state, team) {
    const { turnText, isMyTurn } = this._computeTurnView(state, team);

    const indicator = document.querySelector('.turn-indicator');
    if (indicator) {
      if (indicator.textContent !== turnText) indicator.textContent = turnText;
      indicator.classList.toggle('turn-indicator--active', isMyTurn);
    }

    const banner = document.querySelector('.phase-guidance-card');
    if (banner) banner.classList.toggle('phase-guidance-card--wait', !isMyTurn);

    const inner = document.querySelector('.inner');
    let overlay = document.querySelector('.wait-overlay');
    if (isMyTurn) {
      if (overlay) overlay.remove();
    } else if (inner) {
      if (!overlay) {
        overlay = document.createElement('div');
        overlay.className = 'wait-overlay';
        overlay.innerHTML = '<div class="wait-overlay-msg"></div>';
        inner.insertBefore(overlay, inner.firstChild);
      }
      const msg = overlay.querySelector('.wait-overlay-msg');
      if (msg && msg.textContent !== turnText) msg.textContent = turnText;
    }

    this._updHtml('advance-button-container', this._renderAdvanceButton(state));
  }

  _incrementalUpdate(state, team) {
    const isSOC = team === 'soc';
    const my = state.my_player;
    const target = state.apt_target;
    const stages = target ? (target.stages || []) : [];
    const current = stages.find(s => s.current) || stages.filter(s => s.done).pop() || (target ? target.stages[0] : null);
    const targetDesc = current ? `Stage ${current.index}: ${current.name}` : (target ? `Stage ${target.current_stage}` : '-');
    const targetTitle = target ? target.title : 'Kein Ziel';

    const enemyPoints = isSOC
      ? this._getTeamPoints(state.players, 'APT')
      : this._getTeamPoints(state.players, 'SOC');

    const subPhase = (state.stats || {}).sub_phase;
    const phaseText = (state.phase === 'ACTION' && subPhase) ? `ACTION (${subPhase})` : state.phase;

    // 1. Update Header Values
    this._upd('val-target-title', targetTitle);
    this._upd('val-target-desc', targetDesc);
    this._upd('val-round', state.round_number);
    this._upd('val-phase', phaseText);
    this._upd('val-my-points', my.points);
    this._upd('val-enemy-points', enemyPoints);

    // 1b. Zug-Anzeige abgleichen.
    // Das .wait-overlay (fixed, blur) und der "Weiter"-Button stecken im
    // Status-Header, der hier NICHT neu gebaut wird. Ohne diesen Abgleich
    // bleibt ein veraltetes Overlay ueber dem Button liegen — oder es fehlt,
    // obwohl der Gegner am Zug ist.
    this._syncTurnChrome(state, team);

    // 2. Update Sub-Containers if they changed
    const phaseInfoHtml = this._renderPhaseInfoRow(state.phase, team, state);
    this._updHtml('phase-info-container', phaseInfoHtml);

    // Hand/Shop check - only update if data changed (to keep scroll/collapsible state)
    if (this.prevState && this.prevState.my_player) {
       const prevHandIds = this.prevState.my_player.hand.map(c => c.instance_id).join(',');
       const currHandIds = my.hand.map(c => c.instance_id).join(',');
       // _forceHandRerender: die Handkarten werden zusaetzlich nach
       // pendingRevelation gefiltert. Wird eine Karte enthuellt, aendern sich
       // die IDs im State NICHT — ohne dieses Flag bliebe die gekaufte Karte
       // im DOM unsichtbar, bis irgendwann eine andere Aenderung kommt.
       if (this._forceHandRerender || prevHandIds !== currHandIds || my.hand.length !== this.prevState.my_player.hand.length) {
          this._forceHandRerender = false;
          this._updHtml('hand-container', this._renderHandWithDiscard(my.hand, my.hand.length > 7));
          this._updHtml('full-cards', this._fullCardTemplates(state));
       }

       // Auch der Kaufzaehler muss den Shop neu zeichnen — sonst bliebe die
       // Restanzeige stehen, wenn eine Karte nichts kostet.
       if (this.prevState.my_player.points !== my.points
           || this.prevState.cost_multiplier !== state.cost_multiplier
           || this._kaeufeUebrig(this.prevState) !== this._kaeufeUebrig(state)) {
          const shopHtml = this.renderShop(isSOC ? 'SOC' : 'APT', my.points, state.cost_multiplier, state.phase, this._kaeufeUebrig(state), this._kaufBlockGrund(state));
          this._updHtml('shop-container', shopHtml);
       }

       // Facedown cards check
       const prevFD = (this.prevState.stats || {}).facedown_cards || {};
       const currFD = (state.stats || {}).facedown_cards || {};
       const prevMyFD = prevFD[String(my.id)] || [];
       const currMyFD = currFD[String(my.id)] || [];

       if (prevMyFD.length !== currMyFD.length || JSON.stringify(prevMyFD) !== JSON.stringify(currMyFD)) {
          this._updHtml('facedown-container', this._renderFacedownCards(state));
       }

       // Gespielte Karten, aktive Effekte und Verteidigungen wurden hier bisher
       // gar nicht aktualisiert — eine gerade aktivierte Karte tauchte erst beim
       // naechsten Vollrender (Phasenwechsel) im Aktionsbereich auf.
       const alsTitel = (liste) => (liste || []).map(c => c.instance_id || c.title || c.card_id).join(',');
       const prevGespielt = alsTitel((this.prevState.players || []).flatMap(pl => pl.played_cards || []));
       const currGespielt = alsTitel((state.players || []).flatMap(pl => pl.played_cards || []));
       if (prevGespielt !== currGespielt) {
          this._updHtml('played-cards-container', this._renderPlayedCards(state));
       }

       const team = isSOC ? 'soc' : 'apt';
       if (alsTitel(this.prevState.my_player.active_effects) !== alsTitel(my.active_effects)) {
          this._updHtml('effects-container', this.renderEffectsList(my.active_effects, team, STRINGS.panels.active_effects));
       }

       const prevDef = JSON.stringify(this._activeDefenseSignatur(this.prevState));
       const currDef = JSON.stringify(this._activeDefenseSignatur(state));
       if (prevDef !== currDef) {
          this._updHtml('defenses-container', this._renderActiveDefenses(state, team));
       }
    }

     // 3. Turn Change Audio Notification & Income Overlay
     if (this.prevState && state.phase !== this.prevState.phase) {
        if (state.phase === 'BUDGET') {
            this.renderIncomeOverlay(state);
        }
        
        if (state.phase === 'ACTION') {
            const prevSub = (this.prevState.stats || {}).sub_phase;
            const currSub = (state.stats || {}).sub_phase;
            
            if (prevSub !== currSub) {
                let turnedToMe = false;
                if (currSub === 'a' && isSOC) turnedToMe = true;
                if (currSub === 'b' && !isSOC) turnedToMe = true;
                if (currSub === 'c' && isSOC) turnedToMe = true;
                
                if (turnedToMe) {
                    gameSounds.play('notification');
                }
            }
        }
     }
  }

  _upd(id, val) {
    const el = document.getElementById(id);
    if (el && el.textContent !== String(val)) el.textContent = val;
    // Die eingeklappte Kopfleiste zeigt dieselben Werte noch einmal. IDs sind
    // eindeutig, deshalb spiegelt sie ueber data-mirror mit — so bleibt jeder
    // bestehende _upd-Aufruf unveraendert gueltig.
    document.querySelectorAll(`[data-mirror="${id}"]`).forEach(m => {
      if (m.textContent !== String(val)) m.textContent = val;
    });
  }

  _updHtml(id, html) {
    const el = document.getElementById(id);
    if (el && el.innerHTML !== html) el.innerHTML = html;
  }

  // ── GAMEMASTER VIEW ────────────────────────────

  renderGM(state) {
    const inner = document.querySelector('.inner');
    if (!inner) return;
    inner.className = 'inner inner--wide';

    const socPlayers = state.players.filter(p => p.role.startsWith('SOC'));
    const aptPlayers = state.players.filter(p => p.role.startsWith('APT'));
    const socPoints = socPlayers.reduce((sum, p) => sum + p.points, 0);
    const aptPoints = aptPlayers.reduce((sum, p) => sum + p.points, 0);
    const socCards = socPlayers.reduce((sum, p) => sum + p.hand_count, 0);
    const aptCards = aptPlayers.reduce((sum, p) => sum + p.hand_count, 0);

    const muteIcon = gameSounds.muted ? '🔇' : '🔊';

    inner.innerHTML = `
      <section class="status-header status-header--gm">
        <div style="display: flex; justify-content: space-between; align-items: center;">
          <h1 class="status-header-title">SOC-PANIC GameMaster</h1>
          <div style="display: flex; gap: 8px;">
            <!-- Mute/Leave removed -->
          </div>
        </div>
        <div class="status-header-row">
          <div class="pill pill--gm">
            <span class="pill-label">Spielcode</span>
            <span class="pill-value" style="letter-spacing:0.15em;font-family:'Courier New',monospace;">${state.room_code}</span>
          </div>
          <div class="pill pill--gm">
            <span class="pill-label">Runde</span>
            <span class="pill-value">${state.round_number}</span>
          </div>
          <div class="pill pill--gm phase">
            <span class="pill-label">Phase</span>
            <span class="pill-value" id="val-phase">${state.phase}</span>
          </div>
          <div class="pill pill--gm phase" id="phase-timer-pill" style="display:none; border-color:rgba(255,255,255,0.2);">
            <span class="pill-label">Timer</span>
            <span class="pill-value" id="val-phase-timer">30s</span>
          </div>
        </div>
      </section>
      ${this._renderEventArea(state)}
      <div class="gm-columns">
        <div>
          <section class="panel panel--soc">
            <div class="panel-title">&#128737; SOC Status</div>
            <div class="status-header-row" style="margin-top:6px;">
              <div class="pill pill--soc" style="flex:1 1 45%;"><span class="pill-label">Punkte</span><span class="pill-value">${socPoints}</span></div>
              <div class="pill pill--soc" style="flex:1 1 45%;"><span class="pill-label">Handkarten</span><span class="pill-value">${socCards}</span></div>
            </div>
          </section>
          <section class="panel panel--apt">
            <div class="panel-title">&#128128; APT Status</div>
            <div class="status-header-row" style="margin-top:6px;">
              <div class="pill pill--apt" style="flex:1 1 45%;"><span class="pill-label">Punkte</span><span class="pill-value">${aptPoints}</span></div>
              <div class="pill pill--apt" style="flex:1 1 45%;"><span class="pill-label">Handkarten</span><span class="pill-value">${aptCards}</span></div>
            </div>
            ${state.apt_target ? `<p style="margin:6px 0 0;font-size:0.85rem;opacity:0.8;">Target: ${this._esc(state.apt_target.title || '')} – Stage ${state.apt_target.current_stage}</p>` : ''}
          </section>
          <section class="panel panel--gm" style="text-align:center;">
            <div style="font-size:2.5rem;font-weight:900;color:#f28c28;text-shadow:0 0 20px rgba(242,140,40,0.4);">Runde ${state.round_number}</div>
            <div style="font-size:1.2rem;font-weight:700;opacity:0.8;margin-top:4px;">Phase: ${state.phase}</div>
          </section>
        </div>
        <div>
          <section class="panel panel--gm">
            <div class="panel-title">Phasensteuerung</div>
            <div class="phase-control">
              ${['BUDGET','SHOP','ACTION','CLEANUP'].map(p =>
                `<button class="phase-control-btn${p === state.phase ? ' active' : ''}">${p}</button>`
              ).join('')}
            </div>
            <button class="phase-next-btn" onclick="window.gameAPI.advancePhase()">Nachste Phase &#9654;</button>
          </section>
          <section class="panel panel--gm">
            <div class="panel-title">Timer</div>
            <div class="timer-display">03:00</div>
            <div class="timer-controls">
              <button class="timer-btn timer-btn--start">Start</button>
              <button class="timer-btn timer-btn--pause">Pause</button>
              <button class="timer-btn timer-btn--reset">Reset</button>
            </div>
          </section>
        </div>
        <div class="gm-full-width">
          <section class="panel panel--gm">
            <div class="panel-title">Spielprotokoll</div>
            <div class="game-log">${this.renderGameLog(state.log)}</div>
          </section>
        </div>
      </div>
    `;

    this._initTimer();
  }

  // ── CYREM VIEW ────────────────────────────

  renderCYREM(state) {
    const inner = document.querySelector('.inner');
    if (!inner) return;
    inner.className = 'inner inner--medium';

    const scenario = state.active_scenario;
    const muteIcon = gameSounds.muted ? '🔇' : '🔊';

    inner.innerHTML = `
      <section class="status-header status-header--cyrem">
        <div style="display: flex; justify-content: space-between; align-items: center;">
          <h1 class="status-header-title">CYREM Coordinator</h1>
          <div style="display: flex; gap: 8px;">
            <!-- Mute/Leave removed -->
          </div>
        </div>
        <div class="status-header-row">
          <div class="pill pill--cyrem"><span class="pill-label">Aktives Spiel</span><span class="pill-value">${state.room_code}</span></div>
          <div class="pill pill--cyrem"><span class="pill-label">Runde</span><span class="pill-value">${state.round_number}</span></div>
          <div class="pill pill--cyrem"><span class="pill-label">Phase</span><span class="pill-value">${state.phase}</span></div>
        </div>
      </section>
      ${this._renderEventArea(state)}
      <h2 class="section-title">Szenario wahlen</h2>
      <div class="scenario-grid" id="scenario-grid"></div>
      ${scenario ? `
        <div id="active-scenario">
          <section class="panel panel--cyrem">
            <div class="panel-title">Aktives Szenario: ${this._esc(scenario.title)}</div>
            <h3 class="section-title" style="margin-top:8px;">Szenario</h3>
            <ul class="effect-list">${(scenario.scenario || []).map(s => `<li>${this._esc(s)}</li>`).join('')}</ul>
            <h3 class="section-title">Lernziele</h3>
            <ul class="effect-list">${(scenario.learning_goals || []).map(s => `<li>${this._esc(s)}</li>`).join('')}</ul>
            <h3 class="section-title">Moderator-Aktionen</h3>
            <ul class="effect-list">${(scenario.moderator_actions || []).map(s => `<li>${this._esc(s)}</li>`).join('')}</ul>
          </section>
          <h2 class="section-title">Injects auslosen</h2>
          <div class="inject-bar">
            ${(scenario.injects || []).map(inj =>
              `<button class="inject-btn" onclick="window.gameAPI.cyremInject('${this._esc(inj)}')">${this._esc(inj)}</button>`
            ).join('')}
          </div>
        </div>
      ` : ''}
      <section class="panel panel--cyrem mt-12">
        <div class="panel-title">Aktives Spiel</div>
        <div class="status-header-row" style="margin-top:6px;">
          <div class="pill pill--soc" style="flex:1 1 45%;"><span class="pill-label">SOC</span><span class="pill-value">${this._getTeamPoints(state.players, 'SOC')}</span></div>
          <div class="pill pill--apt" style="flex:1 1 45%;"><span class="pill-label">APT</span><span class="pill-value">${this._getTeamPoints(state.players, 'APT')}</span></div>
        </div>
      </section>
      <h2 class="section-title">Notizen</h2>
      <textarea class="notes-area" placeholder="Beobachtungen..." id="cyrem-notes">${this._esc(state.cyrem_notes || '')}</textarea>
      <div class="game-footer">${(typeof deployStand === 'function' && deployStand()) ? 'SOC-PANIC \u00b7 ' + deployStand() : 'game.soc-panic.de'}</div>
    `;

    // Load scenarios into grid
    this._loadScenarioGrid();

    // Notes auto-save
    const notes = document.getElementById('cyrem-notes');
    if (notes) {
      let timer;
      notes.addEventListener('input', () => {
        clearTimeout(timer);
        timer = setTimeout(() => window.gameAPI.cyremNotes(notes.value), 1000);
      });
    }
  }

  // ── ENDSCREEN ──────────────────────────────────

  renderEndscreen(state) {
    const wrapper = document.querySelector('.page-wrapper');
    if (!wrapper) return;

    this._updateDocumentTitle(state);

    // Die Overlays (Rundenbericht, Kartenansicht, Wartehinweis) haengen als
    // position:fixed neben der .page-wrapper und ueberleben deshalb deren
    // innerHTML-Austausch. Ein beim Spielende offener Rundenbericht legte sich
    // mit z-index 999 komplett ueber den Endscreen — er war da, nur unsichtbar.
    document.querySelectorAll('.card-overlay.active').forEach(o => {
      o.classList.remove('active');
      o.setAttribute('aria-hidden', 'true');
    });
    document.querySelectorAll('.wait-overlay').forEach(o => o.remove());

    // Der Endscreen wird pro Spielende mehrfach gezeichnet (gemessen: 4x) —
    // aus renderState() ueber das state_update und aus dem game_over-Handler
    // in game.js, beides ueber mehrere Polls. prevState taugt deshalb nicht
    // als Waechter: alle Aufrufe sehen denselben Vorzustand, und der Jingle
    // lief entsprechend oft uebereinander.
    if (!this._endscreenSoundPlayed) {
      this._endscreenSoundPlayed = true;
      const my = state.my_player;
      const myRole = my ? my.role : '';
      const isSpectator = myRole === 'SPECTATOR' || myRole === 'GM' || myRole === 'CYREM';
      if (!isSpectator) {
        // Wie im Backend (WinChecker::baseRole): APT_LLM/SOC_LLM zaehlen zu
        // ihrer Basisseite, und ein uebergelaufener SOC gewinnt mit dem APT.
        const myTeam = (my && my.switched_to_apt) ? 'APT' : myRole.replace(/_LLM$/, '');
        gameSounds.play(state.winner === myTeam ? 'game_won' : 'game_lost');
      }
    }

    const isAPT = state.winner === 'APT';
    const stats = state.stats || {};

    wrapper.innerHTML = `
      <div class="endscreen endscreen--${isAPT ? 'apt' : 'soc'}">
        <div class="endscreen-icon">${isAPT ? '&#128128;' : '&#128737;'}</div>
        <div class="endscreen-title">${isAPT ? STRINGS.endscreen.major_breach : STRINGS.endscreen.containment}</div>
        <div class="endscreen-subtitle">${this._winReasonText(state.winner, state.win_reason)}</div>
        <div class="endscreen-stats">
          <h3>${STRINGS.endscreen.stats}</h3>
          <div class="stat-row"><span>${STRINGS.endscreen.rounds}</span><span class="stat-value">${state.round_number}</span></div>
          <div class="stat-row"><span>Karten gespielt (SOC)</span><span class="stat-value">${stats.cards_played_soc || 0}</span></div>
          <div class="stat-row"><span>Karten gespielt (APT)</span><span class="stat-value">${stats.cards_played_apt || 0}</span></div>
          <div class="stat-row"><span>SOC-Punkte (Ende)</span><span class="stat-value text-soc">${this._getTeamPoints(state.players, 'SOC')}</span></div>
          <div class="stat-row"><span>APT-Punkte (Ende)</span><span class="stat-value text-apt">${this._getTeamPoints(state.players, 'APT')}</span></div>
          ${state.apt_target ? `<div class="stat-row"><span>Höchste Stage erreicht</span><span class="stat-value">${state.apt_target.current_stage}</span></div>` : ''}
          <div class="stat-row"><span>Konter eingesetzt</span><span class="stat-value">${stats.counters_used || 0}</span></div>
        </div>
        <div class="endscreen-actions">
          <button class="endscreen-btn" onclick="window.gameAPI.clear(); location.href='index.html'">${STRINGS.endscreen.new_game}</button>
        </div>
      </div>
    `;
  }

  _winReasonText(winner, reason) {
    const reasons = {
      'target_completed': 'Das APT-Team hat die Infrastruktur kompromittiert.',
      'soc_points_zero': 'Das SOC-Team hat keine Punkte mehr.',
      'apt_points_zero': 'Das APT-Team hat keine Punkte mehr.',
      'soc_decks_empty': 'Das SOC-Team hat keine Karten mehr im Stapel.',
      'apt_decks_empty': 'Das APT-Team hat keine Karten mehr im Stapel.',
      'apt_stalled': 'Die SOC-Verteidigung hat 3 Runden in Folge gehalten!',
      'survived_all_rounds': 'Das SOC-Team hat alle Runden \u00fcberstanden!',
    };
    return reasons[reason] || (winner === 'APT'
      ? 'Das APT-Team hat die Infrastruktur kompromittiert.'
      : 'Das SOC-Team hat den Angriff erfolgreich abgewehrt!');
  }

  // ── COMPONENT RENDERERS ────────────────────────

  /**
   * Einzige Quelle der Wahrheit dafuer, wer gerade am Zug ist.
   * Wird sowohl vom Voll-Render (renderStatusHeader) als auch vom
   * inkrementellen Update benutzt, damit beide Pfade nie auseinanderlaufen.
   */
  _computeTurnView(state, team) {
    const isSOC = team === 'soc';
    const my = state.my_player;
    const subPhase = (state.stats || {}).sub_phase;

    const pendingDiceAction = (state.pending_actions || []).find(a => a.action_type === 'dice_roll' && !a.resolved);
    const hasPendingDice = !!pendingDiceAction;
    const iMustRoll = hasPendingDice && (pendingDiceAction.data.played_by === my.id);

    let turnText = 'Gleichzeitig';
    if (hasPendingDice) {
      turnText = iMustRoll ? 'Du musst w\u00fcrfeln!' : 'Gegner w\u00fcrfelt...';
    } else if (state.phase === 'ACTION') {
      if (subPhase === 'a') turnText = 'Am Zug: SOC Team (Verdeckt)';
      else if (subPhase === 'b') turnText = 'Am Zug: APT Team (Angriff)';
      else if (subPhase === 'c') turnText = 'Am Zug: SOC Team (Reaktion)';
      else if (subPhase === 'd') turnText = 'Aufl\u00f6sung';
    } else if (state.phase === 'SHOP') {
      turnText = 'Shop Phase (Alle)';
    }

    let isMyTurn = false;
    if (iMustRoll) {
      isMyTurn = true;
    } else if (!hasPendingDice) {
      if (state.phase === 'ACTION') {
        if (subPhase === 'a' && isSOC) isMyTurn = true;
        if (subPhase === 'b' && !isSOC) isMyTurn = true;
        if (subPhase === 'c' && isSOC) isMyTurn = true;
      } else if (['SHOP', 'BUDGET', 'SETUP', 'EVENT', 'CLEANUP'].includes(state.phase)) {
        isMyTurn = !my.phase_ready;
      }
    }

    return { turnText, isMyTurn, hasPendingDice, iMustRoll };
  }

  renderStatusHeader(state, team) {
    const my = state.my_player;
    const isSOC = team === 'soc';
    const myPoints = my.points;
    const target = state.apt_target;
    const stages = target ? (target.stages || []) : [];
    const current = stages.find(s => s.current) || stages.filter(s => s.done).pop() || (target ? target.stages[0] : null);
    const targetDesc = current ? `Stage ${current.index}: ${current.name}` : (target ? `Stage ${target.current_stage}` : '-');
    const targetTitle = target ? target.title : 'Kein Ziel';

    const enemyLabel = isSOC ? 'APT-Punkte' : 'SOC-Punkte';
    const enemyPoints = isSOC
      ? this._getTeamPoints(state.players, 'APT')
      : this._getTeamPoints(state.players, 'SOC');

    const clickHandler = !isSOC && target ? `onclick="gameSounds.play('click'); window.gameRenderer._showTargetCard('${target.card_id}')" style="cursor:pointer;"` : '';

    const phaseText = STRINGS.phases[state.phase] ? STRINGS.phases[state.phase].title : state.phase;
    const { turnText, isMyTurn } = this._computeTurnView(state, team);

    const muteIcon = gameSounds.muted ? '🔇' : '🔊';

    const guidanceContent = this._renderPhaseInfoRow(state.phase, team, state);
    const bannerClass = isMyTurn ? 'phase-guidance-card' : 'phase-guidance-card phase-guidance-card--wait';
    const bannerHtml = guidanceContent ? `<div style="display:flex; justify-content:center; margin-bottom:15px;">${guidanceContent}</div>` : '';

    // Das .wait-overlay bleibt bewusst ausserhalb der Kopfzone: es liegt fixed
    // ueber der ganzen Seite und darf vom Einklappen nicht mitversteckt werden.
    return `
      ${!isMyTurn ? `
        <div class="wait-overlay">
           <div class="wait-overlay-msg">${turnText}</div>
        </div>
      ` : ''}

      <div class="header-zone ${this.headerCollapsed ? 'header-zone--collapsed' : ''}" id="header-zone">
        <div class="header-bar" id="header-bar" onclick="window.gameRenderer.toggleHeader()"
             role="button" tabindex="0" aria-expanded="false" aria-label="Kopfbereich aufklappen">
          <span class="header-bar-item"><span class="header-bar-label">R</span><span class="header-bar-value" data-mirror="val-round">${state.round_number}</span></span>
          <span class="header-bar-item header-bar-item--phase"><span class="header-bar-value" data-mirror="val-phase">${phaseText}</span></span>
          <span class="header-bar-spacer"></span>
          <span class="header-bar-item"><span class="header-bar-label header-bar-label--${team}">${isSOC ? 'SOC' : 'APT'}</span><span class="header-bar-value header-bar-value--${team}" data-mirror="val-my-points">${myPoints}</span></span>
          <span class="header-bar-item"><span class="header-bar-label header-bar-label--${isSOC ? 'apt' : 'soc'}">${isSOC ? 'APT' : 'SOC'}</span><span class="header-bar-value header-bar-value--${isSOC ? 'apt' : 'soc'}" data-mirror="val-enemy-points">${enemyPoints}</span></span>
          <button class="header-bar-help" type="button" onclick="event.stopPropagation(); window.gameRenderer.openHilfe()"
                  aria-label="Anleitung zu dieser Phase" title="Anleitung zu dieser Phase">?</button>
          <span class="header-bar-chevron">&#9662;</span>
        </div>

        <div class="header-full">
          ${bannerHtml}

      <section class="status-header status-header--${team}">
        <button class="header-help-btn" type="button" onclick="event.stopPropagation(); window.gameRenderer.openHilfe()"
                aria-label="Anleitung zu dieser Phase" title="Anleitung zu dieser Phase">?</button>
        <button class="header-collapse-btn" type="button" onclick="window.gameRenderer.toggleHeader()"
                aria-label="Kopfbereich einklappen" title="Kopfbereich einklappen">&#9652;</button>
        <div class="turn-indicator ${isMyTurn ? 'turn-indicator--active' : ''}">${turnText}</div>
        <div class="status-header-main-row" style="display: flex; justify-content: space-between; align-items: center; width: 100%; gap: 6px;">
          <div class="status-header-target" ${clickHandler} style="flex: 1; margin: 0;">
            <div class="target-info">
              <img src="icons/apttarget.png" class="target-icon" alt="Target">
              <div class="target-title" id="val-target-title">${this._esc(targetTitle)}</div>
            </div>
            <div class="target-status">
              <div class="target-status-label">Aktueller Status:</div>
              <div class="target-stage" id="val-target-desc">${this._esc(targetDesc)}</div>
            </div>
          </div>
          
          <div class="status-header-compact-pills">
             <div class="compact-pill">
                <span class="compact-pill-label">Runde</span>
                <span class="compact-pill-value" id="val-round">${state.round_number}</span>
             </div>
             <div class="compact-pill">
                <span class="compact-pill-label">Phase</span>
                <span class="compact-pill-value" id="val-phase">${phaseText}</span>
             </div>
             <div class="compact-pill" id="phase-timer-pill" style="display:none; border-color:rgba(255,255,255,0.2);">
                <span class="compact-pill-label">Timer</span>
                <span class="compact-pill-value" id="val-phase-timer">30s</span>
             </div>
             <div class="compact-pill" id="extra-turn-pill" style="${(state.stats || {}).extra_play ? '' : 'display:none;'} border-color:#39ff14;">
                <span class="compact-pill-label" style="color:#39ff14;">Extra-Zug</span>
                <span class="compact-pill-value" style="color:#39ff14;">Aktiv</span>
             </div>
          </div>

          <div style="display: flex; gap: 8px; align-items: center;">
            ${(state.is_spectator || state.my_player.role === 'GM' || state.my_player.role === 'SPECTATOR') ? `
              <label class="auto-follow-label" title="Automatischer Wechsel der Perspektive">
                <input type="checkbox" id="auto-follow-toggle" ${this.autoFollow ? 'checked' : ''}>
                <span>Auto-Follow</span>
              </label>
            ` : ''}
            <!-- Mute/Leave removed -->
          </div>
        </div>
        <div class="status-header-row" style="margin-top: 10px;">
          <div class="pill pill--${team}"><span class="pill-label">${isSOC ? 'SOC' : 'APT'}-Punkte</span><span class="pill-value" id="val-my-points">${myPoints}</span></div>
          <div class="pill pill--enemy-${isSOC ? 'apt' : 'soc'}"><span class="pill-label">${enemyLabel}</span><span class="pill-value" id="val-enemy-points">${enemyPoints}</span></div>
        </div>
      </section>
        </div>
      </div>
    `;
  }

  /**
   * Sprungmarke in der Anleitung, die zur aktuellen Spielsituation passt —
   * damit der Hilfe-Knopf nicht auf einer Uebersicht landet, sondern genau
   * bei dem Kapitel, das gerade dran ist.
   */
  _hilfeAnker(state) {
    const phase = state ? state.phase : null;
    if (phase === 'ACTION') {
      const sub = (state.stats || {}).sub_phase || 'a';
      return { a: 'aktion-a', b: 'aktion-b', c: 'aktion-c' }[sub] || 'aktion';
    }
    return {
      BUDGET: 'budget',
      SHOP: 'shop',
      EVENT: 'event',
      CLEANUP: 'cleanup',
      GAME_OVER: 'sieg',
      LOBBY: 'worum-gehts',
      LOADING: 'worum-gehts',
    }[phase] || 'worum-gehts';
  }

  /** Oeffnet die Anleitung beim Kapitel der aktuellen Phase. */
  openHilfe() {
    gameSounds.play('click');
    const anker = this._hilfeAnker(this.lastState || this.currentState);
    window.open('/hilfe.html#' + anker, '_blank', 'noopener');
  }

  /** Klappt Infokarte und Statuskarte gemeinsam ein und aus. */
  toggleHeader() {
    gameSounds.play('click');
    this.headerCollapsed = !this.headerCollapsed;
    try {
      localStorage.setItem('soc_panic_header_collapsed', String(this.headerCollapsed));
    } catch (e) { /* Privatmodus: dann gilt die Wahl nur fuer diese Sitzung */ }
    this._applyHeaderCollapsed();
  }

  /**
   * Setzt den Einklapp-Zustand am DOM, ohne den Kopfbereich neu zu bauen —
   * ein Neuaufbau wuerde laufende Timer-Anzeigen und Fokus verlieren.
   */
  _applyHeaderCollapsed() {
    const zone = document.getElementById('header-zone');
    if (!zone) return;
    zone.classList.toggle('header-zone--collapsed', this.headerCollapsed);
    const bar = document.getElementById('header-bar');
    if (bar) {
      bar.setAttribute('aria-expanded', String(!this.headerCollapsed));
      bar.setAttribute('aria-label', this.headerCollapsed ? 'Kopfbereich aufklappen' : 'Kopfbereich einklappen');
    }
  }
  
  _renderPhaseInfoRow(phase, team, state) {
    const hasPendingDice = state.pending_actions && state.pending_actions.some(a => a.action_type === 'dice_roll' && !a.resolved);
    
    const infos = {
      'BUDGET': { icon: '&#128176;', text: '<strong>Budget erhalten!</strong> Klicke unten auf den orangefarbenen Button <strong>"Weiter zum Event"</strong>.' },
      'EVENT':  { 
          icon: '&#127922;', 
          text: hasPendingDice 
            ? '<strong>Zufälliges Ereignis!</strong> Warte auf das Würfelergebnis.' 
            : '<strong>Zufälliges Ereignis!</strong> Klicke unten auf <strong>"Weiter zur Action"</strong>.' 
      },
      'SHOP':   { icon: '&#128722;', text: '<strong>Shop geöffnet:</strong> Kaufe Karten oder klicke auf <strong>"Einkauf beenden"</strong>.' },
      'ACTION': { icon: '&#9889;',   text: 'Aktionsphase.' },
      'CLEANUP':{ icon: '&#128465;', text: '<strong>Aufräumen:</strong> Behalte max. 7 Karten. Klicke dann auf <strong>"Nächste Runde"</strong>.' },
    };

    if (phase === 'ACTION' && state) {
      const sub = (state.stats || {}).sub_phase || 'a';
      const points = state.my_player.points;
      const isSOC = team === 'soc';
      const isAPT = !isSOC;
      
      const iMustRoll = state.pending_actions && state.pending_actions.some(a => a.action_type === 'dice_roll' && !a.resolved && a.data.played_by === String(state.my_player.id));

      let guidance = '';
      if (iMustRoll) {
          guidance = `<span class="guidance-icon">&#127922;</span> 
                     <div style="flex:1;"><strong>DU MUSST WÜRFELN!</strong> Klicke auf den Button rechts.</div>
                     <button class="phase-btn action-btn--prominent" style="padding:10px 20px; font-size:1rem;" onclick="window.gameRenderer.handleDiceRoll()">JETZT WÜRFELN!</button>`;
          return guidance;
      }

      if (sub === 'a') {
        guidance = isSOC 
          ? `<span class="guidance-icon">&#128737;</span> <div><strong>Dein Zug:</strong> Wähle <strong>Verteidigungskarten</strong> und lege sie <strong>verdeckt</strong> ab. Klicke danach auf <strong>'Vorbereitung beenden'</strong>.</div>`
          : `<span class="guidance-icon">&#9203;</span> <div><strong>Warten auf SOC:</strong> Das SOC-Team bereitet die Verteidigung vor.</div>`;
      } else if (sub === 'b') {
        guidance = isAPT
          ? `<span class="guidance-icon">&#128128;</span> <div><strong>Dein Zug:</strong> Starte den <strong>Angriff!</strong> Spiele Karten aus deiner Hand. Klicke danach auf <strong>'Angriff beenden'</strong>.</div>`
          : `<span class="guidance-icon">&#9203;</span> <div><strong>Warten auf APT:</strong> Das APT-Team führt Angriffe durch.</div>`;
      } else if (sub === 'c') {
        guidance = isSOC
          ? `<span class="guidance-icon">&#9889;</span> <div><strong>Dein Zug:</strong> Reagiere! Aktiviere <strong>verdeckte Karten</strong> oder spiele Handkarten. Klicke danach auf <strong>'Reaktion beenden'</strong>.</div>`
          : `<span class="guidance-icon">&#9203;</span> <div><strong>Warten auf SOC:</strong> Das SOC-Team reagiert auf deinen Angriff.</div>`;
      } else if (sub === 'd') {
        guidance = `<span class="guidance-icon">&#9889;</span> <div><strong>Auflösung:</strong> Die Effekte werden verarbeitet. Warte kurz...</div>`;
      }
      
      return `<div class="status-header-guidance">${guidance}</div>`;
    }

    const info = infos[phase];
    if (!info) return '';
    const localized = STRINGS.phases[phase];
    return `
      <div class="status-header-guidance">
        <span class="guidance-icon">${info.icon}</span>
        <div>${localized ? localized.text : info.text}</div>
      </div>
    `;

  }

  renderPhaseBar(phase, team, state) {
    return `
      ${this._renderPhaseInfobox(phase, team, state)}
    `;
  }

  renderMiniCard(card, isNew = false) {
    const cat = (card.category || '').toLowerCase().replace(/[_ ]/g, '');
    const catMap = {
      'apttools': 'apttool', 'apttargets': 'apttarget',
      'defense': 'defense', 'tool': 'tool', 'event': 'event',
      'management': 'management', 'insider': 'insider', 'bug': 'bug',
    };
    const cssClass = catMap[cat] || cat;
    const icon = card.icon || `${cssClass}.png`;
    const costText = card.cost !== null && card.cost !== undefined
      ? (card.cost < 0 ? `Wert: +${Math.abs(card.cost)}` : `Kosten: ${card.cost}`)
      : '';

    const toolClass = card.tool_class || '';
    const stageBadge = toolClass
      ? `<span class="mini-card-stage mini-card-stage--${toolClass.toLowerCase()}">${toolClass}</span>`
      : '';

    const entryClass = isNew ? 'card-entry' : '';

    return `
      <button class="mini-card ${cssClass} ${entryClass}"
              data-card-id="${card.instance_id}"
              data-instance-id="${card.instance_id}"
              data-category="${card.category || ''}"
              data-cost="${card.cost || 0}">
        <div class="mini-card-header">
          <img src="icons/${this._esc(icon)}" class="mini-card-icon" alt="${this._esc(card.category || '')}">
          <span>${this._esc(card.category || '')}</span>
          ${stageBadge}
        </div>
        <div class="mini-card-title">${this._esc(card.title || '')}</div>
        <div class="mini-card-cost">${costText}</div>
      </button>
    `;
  }

  renderFullCard(card) {
    const cat = (card.category || '').toLowerCase().replace(/[_ ]/g, '');
    const catMap = { 'apttools': 'apttool', 'apttargets': 'apttarget' };
    const cssClass = catMap[cat] || cat;
    const icon = card.icon || `${cssClass}.png`;
    const costBadge = card.cost !== null && card.cost !== undefined ? card.cost : '';
    const textHtml = (card.text || []).join('<br>');

    let diceHtml = '';
    if (card.dice_effect) {
      diceHtml = `
        <div class="card-dice-flex">
          <div class="dice-icon">&#127922;</div>
          <div class="dice-lines">
            <div>1: ${this._esc(card.dice_effect.on_1 || '')}</div>
            <div>2-5: ${this._esc(card.dice_effect.on_normal || '')}</div>
            <div>6: ${this._esc(card.dice_effect.on_6 || '')}</div>
          </div>
        </div>
      `;
    }

    return `
      <div id="${card.instance_id}" class="card card-${cssClass}">
        <div class="card-content">
          <div class="card-header-line">
            <div class="card-cost-badge">${costBadge}</div>
            <div class="card-category-title">${this._esc((card.category || '').replace(/_/g, ' '))}</div>
            <img class="card-header-icon" src="icons/${this._esc(icon)}" alt="">
          </div>
          <h3 class="card-title">${this._esc(card.title || '')}</h3>
          <p class="card-body">${textHtml}</p>
          ${diceHtml}
        </div>
        <div class="card-bottom-row"><span class="card-footer-text">${this._esc(card.footer || '')}</span></div>
      </div>
    `;
  }

  renderTargetTracker(target, fogOfWar) {
    if (!target) return '';
    const stages = target.stages || [];
    const current = stages.find(s => s.current) || stages.filter(s => s.done).pop() || stages[0];
    const currentText = current ? `Stage ${current.index}: ${current.name}` : `Stage ${target.current_stage}`;

    const clickableStyle = !fogOfWar ? 'cursor:pointer; transition: transform 0.2s;' : '';
    const clickHandler = !fogOfWar ? `onclick="window.gameRenderer._showTargetCard('${target.card_id}')"` : '';
    const hoverClass = !fogOfWar ? 'target-panel--clickable' : '';

    return `
      <section class="target-panel ${hoverClass}" style="display:grid; grid-template-columns: 1fr 1fr; gap:10px; align-items:center; ${clickableStyle}" ${clickHandler}>
        <div class="target-header" style="margin:0;">
          <img src="icons/apttarget.png" alt="APT Target" class="target-icon" style="width:32px; height:32px;">
          <div class="target-title" style="font-size:0.9rem;">${this._esc(target.title || 'APT Ziel')}</div>
        </div>
        <div class="target-stage-info" style="text-align:right;">
          <div style="font-size:0.75rem; opacity:0.7;">Aktueller Status:</div>
          <div style="font-size:0.9rem; font-weight:700; color:var(--apt);">${this._esc(currentText)}</div>
        </div>
      </section>
    `;
  }

  _showTargetCard(cardId) {
    const original = document.getElementById(cardId);
    if (!original) return;
    const overlay = document.getElementById('card-overlay');
    const slot = overlay.querySelector('.overlay-card-slot');
    if (slot) {
      slot.innerHTML = '';
      slot.appendChild(original.cloneNode(true));
      overlay.classList.add('active');
      overlay.setAttribute('aria-hidden', 'false');
    }
  }

  renderSynergyChain(chain) {
    const classes = ['RECON', 'LATERAL', 'IMPACT'];
    const active = new Set(chain || []);

    return `
      <h2 class="section-title">Synergie-Kette</h2>
      <div class="synergy-chain">
        ${classes.map((c, i) => `
          <div class="synergy-box${active.has(c) ? ' active' : ''}">${c}<br><span style="font-size:0.65rem;opacity:0.7;">${active.has(c) ? 'Aktiv' : 'Offen'}</span></div>
          ${i < classes.length - 1 ? '<div class="synergy-arrow">&#9654;</div>' : ''}
        `).join('')}
      </div>
    `;
  }

  /**
   * Wie viele Karten der Spieler jetzt noch kaufen kann. Es binden zwei
   * Grenzen, und in der Praxis fast immer die zweite: das Rundenlimit
   * (MAX_KAEUFE_PRO_RUNDE) und der Platz im Handblatt. Da zu Rundenbeginn auf
   * 5 Karten aufgefuellt wird und HANDLIMIT bei 7 liegt, sind es meist zwei.
   * Angezeigt wird deshalb der tatsaechlich kleinere Wert — alles andere
   * verspricht Kaeufe, die gar nicht moeglich sind.
   */
  _kaeufeUebrig(state) {
    const proSpieler = (state.stats || {}).buys_this_round || {};
    const bereits = proSpieler[String(state.my_player && state.my_player.id)] || 0;
    const ausRundenlimit = Math.max(0, MAX_KAEUFE_PRO_RUNDE - bereits);
    const handGroesse = ((state.my_player || {}).hand || []).length;
    const ausHandplatz = Math.max(0, HANDLIMIT - handGroesse);
    return Math.min(ausRundenlimit, ausHandplatz);
  }

  /** Welche der beiden Grenzen gerade greift — fuer die Erklaerung im Tooltip. */
  _kaufBlockGrund(state) {
    const proSpieler = (state.stats || {}).buys_this_round || {};
    const bereits = proSpieler[String(state.my_player && state.my_player.id)] || 0;
    if (bereits >= MAX_KAEUFE_PRO_RUNDE) {
      return `Kauflimit erreicht (${MAX_KAEUFE_PRO_RUNDE} pro Runde)`;
    }
    const handGroesse = ((state.my_player || {}).hand || []).length;
    if (handGroesse >= HANDLIMIT) {
      return `Handblatt voll (${handGroesse}/${HANDLIMIT}) – spiele oder wirf Karten ab`;
    }
    return '';
  }

  renderShop(role, points, multiplier, phase, kaeufeUebrig = null, blockGrund = '') {
    const isSOC = role === 'SOC';
    const isShopPhase = phase === 'SHOP' || phase === 'BUDGET';
    const limitErreicht = kaeufeUebrig !== null && kaeufeUebrig <= 0;

    // Only show shop during shopping-eligible phases
    if (!isShopPhase) return '';

    const items = isSOC
      ? [
          { icon: 'defense.png', name: STRINGS.shop.defense, category: 'DEFENSE', cost: 10 },
          { icon: 'tool.png', name: STRINGS.shop.tools, category: 'TOOL', cost: 15 },
          { icon: 'management.png', name: 'Management', category: 'MANAGEMENT', cost: 20 },
        ]
      : [
          { icon: 'apttool.png', name: STRINGS.shop.apt_tools, category: 'APT_TOOLS', cost: 10 },
          { icon: 'insider.png', name: STRINGS.shop.insider, category: 'INSIDER', cost: 20 },
        ];

    return `
      <section class="panel panel--${isSOC ? 'soc' : 'apt'}" id="shop-panel">
        <div class="panel-title">${STRINGS.shop.title}${kaeufeUebrig !== null ? ` <span style="opacity:0.7; font-weight:400;">(noch ${kaeufeUebrig} ${kaeufeUebrig === 1 ? 'Kauf' : 'Käufe'})</span>` : ''}</div>
        <div class="panel-body" style="padding-top:8px;">
          ${ `
            <div class="shop-grid">
              ${items.map(item => {
                const actualCost = Math.round(item.cost * (multiplier || 1));
                const canAfford = points >= actualCost;
                const enabled = isShopPhase && canAfford && !limitErreicht;
                const grund = limitErreicht
                  ? (blockGrund || 'Keine weiteren Kaeufe moeglich')
                  : (!canAfford ? `Nicht genug Punkte (${points}/${actualCost})` : '');
                return `
                <div class="shop-item ${!enabled ? 'shop-item--disabled' : ''}"
                     ${enabled ? `onclick="gameSounds.play('buy'); window.gameAPI.buyCard('${item.category}')" style="cursor:pointer;"` : ''}
                     ${grund && isShopPhase ? `title="${grund}"` : ''}>
                  <img src="icons/${item.icon}" class="shop-item-icon" alt="${item.name}">
                  <span class="shop-item-name">${item.name}</span>
                  <span class="shop-item-cost">${actualCost}</span>
                </div>`;
              }).join('')}
            </div>
          `}
        </div>
      </section>
    `;
  }

  _renderActiveDefenses(state, team) {
    const stats = state.stats || {};
    const items = [];

    if (stats.negate_next) items.push(`\u26a1 N\u00e4chste ${stats.negate_next}-Karte wird negiert`);
    if (stats.prevent_card_type) items.push(`\u26d4 N\u00e4chste ${stats.prevent_card_type}-Karte wird verhindert`);
    if (stats.damage_reduction > 0) items.push(`\ud83d\udee1\ufe0f Schadensreduktion: -${stats.damage_reduction}`);
    if (stats.damage_reduction_pct > 0) items.push(`\ud83d\udee1\ufe0f Schadensreduktion: ${stats.damage_reduction_pct}%`);
    if (stats.damage_immune) items.push('\ud83d\udee1\ufe0f N\u00e4chster Angriff: kein Punktverlust');
    if (stats.skip_turn) items.push(`\u23f8 ${stats.skip_turn} muss aussetzen`);
    if (stats.extra_play) items.push('\u23e9 Extra-Zug verf\u00fcgbar');

    if (items.length === 0) return '';
    return `
      <section class="panel panel--${team}">
        <div class="panel-title">Aktive Modifikatoren</div>
        <ul class="effect-list">
          ${items.map(i => `<li>${i}</li>`).join('')}
        </ul>
      </section>
    `;
  }

  renderEffectsList(effects, team, title) {
    if (!effects || effects.length === 0) return '';
    return `
      <section class="panel panel--${team}">
        <div class="panel-title">${title}</div>
        <ul class="effect-list">
          ${effects.map(e => `<li><strong>${this._esc(e.title || '')}</strong> ${this._esc((e.text || []).join(' '))}</li>`).join('')}
        </ul>
      </section>
    `;
  }

  renderGameLog(entries) {
    return (entries || []).map(e => {
      const time = e.timestamp ? new Date(e.timestamp).toLocaleTimeString('de-DE') : '';
      return `
        <div class="game-log-entry">
          <span class="log-time">${time}</span>
          <span class="log-msg log-msg--${e.entry_type}">${this._esc(e.message)}</span>
        </div>
      `;
    }).join('');
  }

  renderCounterWindow(card, timeoutMs) {
    const overlay = document.getElementById('card-overlay');
    if (!overlay) return;

    const timeout = timeoutMs || 15000;
    const slot = overlay.querySelector('.overlay-card-slot');
    if (slot) {
      slot.innerHTML = `
        <div class="counter-prompt">
          <h2>Konter-Moglichkeit!</h2>
          <p>Karte: <strong>${this._esc(card.title || '')}</strong></p>
          <p>Konter mit passender Karte oder ablehnen</p>
          <div class="counter-timer" id="counter-timer-bar" style="height:4px;background:var(--soc);border-radius:2px;margin:8px 0;transition:width ${timeout}ms linear;width:100%;"></div>
          <div style="display:flex;gap:8px;margin-top:12px;">
            <button class="phase-btn phase-btn--soc" onclick="window._selectCounterCard()">Kontern</button>
            <button class="phase-btn phase-btn--disabled" onclick="window.gameAPI.declineCounter(); document.getElementById('card-overlay').classList.remove('active');">Ablehnen</button>
          </div>
        </div>
      `;
      // Animate timer bar
      requestAnimationFrame(() => {
        const bar = document.getElementById('counter-timer-bar');
        if (bar) bar.style.width = '0%';
      });
    }
    overlay.classList.add('active');
    overlay.setAttribute('aria-hidden', 'false');

    // Auto-decline when timer expires
    if (this._counterTimer) clearTimeout(this._counterTimer);
    this._counterTimer = setTimeout(() => {
      if (overlay.classList.contains('active')) {
        window.gameAPI.declineCounter();
        overlay.classList.remove('active');
        overlay.setAttribute('aria-hidden', 'true');
      }
    }, timeout);
  }

  renderDiceResult(roll, effect) {
    const overlay = document.getElementById('card-overlay');
    if (!overlay) return;

    const diceFaces = ['\u2680', '\u2681', '\u2682', '\u2683', '\u2684', '\u2685'];
    const face = diceFaces[(roll || 1) - 1] || '\u2680';

    // Stop rolling animation and show result
    const cube = document.getElementById('dice-cube');
    if (cube) {
      cube.classList.remove('dice-rolling');
      cube.classList.add('dice-landed');
      // Show result on the cube after a brief pause
      setTimeout(() => {
        const slot = overlay.querySelector('.overlay-card-slot');
        if (slot) {
          slot.innerHTML = `
            <div class="dice-overlay">
              <h2 class="dice-overlay-title">${STRINGS.notifications.dice_result}</h2>
              <div class="dice-result-display">
                <span class="dice-result-face dice-result-bounce">${face}</span>
                <span class="dice-result-number">${roll}</span>
              </div>
              <div class="dice-result-effect" style="background: rgba(0,0,0,0.4); padding: 15px; border-radius: 8px; margin: 10px 0; border: 1px solid #555;">
                ${this._esc(effect || 'Kein spezieller Effekt.')}
              </div>
              <button class="phase-btn phase-btn--primary" 
                      onclick="window.rollingDice = false; document.getElementById('card-overlay').classList.remove('active');" 
                      style="width:100%;margin-top:20px;padding:16px;font-size:1.2rem;box-shadow: 0 0 15px rgba(242,136,40,0.5);">
                OK - Weiter zum Spiel
              </button>
            </div>
          `;
        }
      }, 1000);
    } else {
      // Fallback if no cube (direct result without animation)
      const slot = overlay.querySelector('.overlay-card-slot');
      if (slot) {
        slot.innerHTML = `
          <div class="dice-overlay">
            <h2 class="dice-overlay-title">${STRINGS.notifications.dice_result}</h2>
            <div class="dice-result-display">
              <span class="dice-result-face dice-result-bounce">${face}</span>
              <span class="dice-result-number">${roll}</span>
            </div>
            <div class="dice-result-effect" style="background: rgba(0,0,0,0.4); padding: 15px; border-radius: 8px; margin: 10px 0; border: 1px solid #555;">
              ${this._esc(effect || 'Kein spezieller Effekt.')}
            </div>
            <button class="phase-btn phase-btn--primary" 
                    onclick="window.rollingDice = false; document.getElementById('card-overlay').classList.remove('active');" 
                    style="width:100%;margin-top:20px;padding:16px;font-size:1.2rem;box-shadow: 0 0 15px rgba(242,136,40,0.5);">
              OK - Weiter zum Spiel
            </button>
          </div>
        `;
      }
      overlay.classList.add('active');
    }
  }

  // ── CARD PLAYED NOTIFICATION ──────────────────

  renderCardDrawnNotification(card) {
    if (!card) return;
    if (card.instance_id) {
      this.pendingRevelation.add(card.instance_id);
    }
    this.drawQueue.push(card);
    
    // If we haven't even seen a state yet, we are likely in the initial deal phase.
    // Block draw queue until intro+income overlay have played (cards arrive before BUDGET state)
    if (!this.introShown) {
        this.isIntroActive = true;
    }

    console.log('[INTRO] renderCardDrawnNotification | card=' + (card.title || card.id) + ' | drawQueue=' + this.drawQueue.length + ' isDrawing=' + this.isDrawing + ' isIntroActive=' + this.isIntroActive + ' isIncomeActive=' + this.isIncomeActive + ' lastState=' + (this.lastState ? 'set' : 'null'));

    if (!this.isDrawing && !this.isIntroActive && !this.isIncomeActive) {
      console.log('[INTRO] --> _processDrawQueue called from renderCardDrawnNotification');
      this._processDrawQueue();
    }
  }

  _processDrawQueue() {
    console.log('[INTRO] _processDrawQueue | drawQueue=' + this.drawQueue.length + ' isIntroActive=' + this.isIntroActive + ' isIncomeActive=' + this.isIncomeActive + ' isDrawing=' + this.isDrawing);
    if (this.drawQueue.length === 0 || this.isIntroActive || this.isIncomeActive) {
      this.isDrawing = false;
      console.log('[INTRO] _processDrawQueue BLOCKED or empty');
      return;
    }
    this.isDrawing = true;
    const card = this.drawQueue.shift();
    console.log('[INTRO] _processDrawQueue --> showing card: ' + (card.title || card.id));
    this._showDrawOverlay(card);
  }

  _showDrawOverlay(card) {
    if (window.gameSounds) window.gameSounds.play('notification');
    
    const overlay = document.createElement('div');
    overlay.className = 'draw-overlay';
    overlay.innerHTML = `
      <div class="draw-overlay-content">
        <div class="draw-title">NEUE KARTE GEZOGEN!</div>
        <div class="draw-card-container">
           ${this._renderFullCard(card)}
        </div>
        <button class="draw-confirm-btn">ZUM HANDBLATT HINZUFÜGEN</button>
      </div>
    `;
    document.body.appendChild(overlay);

    requestAnimationFrame(() => overlay.classList.add('active'));

    overlay.querySelector('.draw-confirm-btn').onclick = () => {
      overlay.classList.remove('active');
      setTimeout(() => {
        overlay.remove();
        if (card.instance_id) {
          this.pendingRevelation.delete(card.instance_id);
        }
        // Sicherheitsnetz: was nicht mehr in der Warteschlange steht, darf
        // auch nicht mehr versteckt sein. Ohne das blieb eine gekaufte Karte
        // bis zum Reload unsichtbar, obwohl sie serverseitig laengst im
        // Handblatt lag.
        if (this.drawQueue.length === 0) {
          this.pendingRevelation.clear();
        }
        // Der Filter aendert die Karten-IDs nicht, deshalb muss der
        // Neuaufbau des Handblatts erzwungen werden.
        this._forceHandRerender = true;
        if (this.currentState) this.renderState(this.currentState);
        this._processDrawQueue();
      }, 400);
    };
  }

  renderInitialHandNotification() {
    console.log('[INTRO] renderInitialHandNotification START | isIntroActive=' + this.isIntroActive + ' pendingIncomeState=' + !!this.pendingIncomeState);
    this.isIntroActive = true;
    // Der Einkommens-Dialog haengt jetzt am Schliessen des Intros, nicht mehr
    // an einem gleich langen Parallel-Timer. Tippt jemand das Intro frueher
    // weg (oder laedt die Seite mitten in Runde 1 neu), lagen sonst beide
    // Overlays uebereinander und waren unlesbar.
    this._showPhaseOverlay(
      "PHASENWECHSEL",
      "Runde 1 – BUDGET-PHASE\n\nWillkommen bei SOC-PANIC! Deine ersten Karten werden jetzt ausgeteilt.",
      4500,
      () => {
        this.isIntroActive = false;
        if (this.pendingIncomeState) {
            this.renderIncomeOverlay(this.pendingIncomeState);
        } else if (!this.isDrawing) {
            this._processDrawQueue();
        }
      }
    );
  }

  renderCardPlayedNotification(state, data) {
    const isEnemy = data.player_role !== (state.my_player.role === 'APT_LLM' ? 'APT' : (state.my_player.role === 'SOC_LLM' ? 'SOC' : state.my_player.role));
    
    if (isEnemy && data.is_hostile) {
        const overlay = document.getElementById('card-overlay');
        if (!overlay) return;
        const slot = overlay.querySelector('.overlay-card-slot');
        if (!slot) return;
        
        slot.innerHTML = `
            <div style="text-align:center;">
                <h2 style="color:#ff4444; margin-bottom:15px;">\u26A0\ufe0f GEGNERISCHER ANGRIFF!</h2>
                <div style="display:flex; justify-content:center; margin-bottom:20px;">
                    ${this.renderFullCard(data.card)}
                </div>
                <div style="background:rgba(0,0,0,0.5); padding:15px; border-radius:10px; margin-bottom:20px; border:1px solid #555;">
                    ${this._esc(data.player_name || 'Gegner')} spielt <strong>${this._esc(data.card.title)}</strong>!
                </div>
                <button class="phase-btn phase-btn--primary" style="width:100%; padding:16px;" onclick="document.getElementById('card-overlay').classList.remove('active')">Verstanden</button>
            </div>
        `;
        overlay.classList.add('active');
        gameSounds.play('damage');
    } else {
        const toast = document.createElement('div');
        toast.className = 'card-played-toast';
        toast.innerHTML = `<strong>${this._esc(data.player_name || 'Spieler')}</strong> spielt <strong>${this._esc(data.card.title)}</strong>`;
        document.body.appendChild(toast);
        setTimeout(() => toast.remove(), 4000);
        gameSounds.play('play');
    }
  }

  renderIncomeOverlay(state) {
    const overlay = document.getElementById('card-overlay');
    if (!overlay) return;
    const slot = overlay.querySelector('.overlay-card-slot');
    if (!slot) return;

    const isFirstRound = state.round_number === 1;

    // state.income_breakdown ist die echte Quelle (Liste aus {label, amount}) —
    // dieselbe, die auch das Einkommens-Panel nutzt. Vorher stand hier
    // state.stats.income_breakdown, das der Server gar nicht liefert; der
    // Dialog zeigte deshalb immer den fest verdrahteten Rueckfallwert von +8
    // (fuer den APT mit +6 schlicht falsch) und in Runde 1 sogar "+0",
    // obwohl das Einkommen laut GAME_FLOW.md auch in Runde 1 ausgezahlt wird.
    const sources = state.income_breakdown || [];
    const total = sources.reduce((sum, s) => sum + (s.amount || 0), 0);

    let rowsHtml = sources
      .map(s => `<tr><td>${this._esc(s.label || '')}</td><td>+${s.amount || 0}</td></tr>`)
      .join('');
    if (!rowsHtml) {
      rowsHtml = `<tr><td>Kein Einkommen</td><td>+0</td></tr>`;
    }
    const tableHtml = `
            <table class="income-table">
                ${rowsHtml}
                <tr style="border-top: 2px solid #f28c28;">
                    <td style="font-weight:800; font-size:1.4rem; padding-top:15px;">GESAMT</td>
                    <td class="income-total" style="padding-top:15px;">+${total}</td>
                </tr>
            </table>`;

    const infoText = isFirstRound
        ? `Du erh\u00e4ltst jetzt deine 5 Startkarten.<br>Anschlie\u00dfend kannst du im Shop weitere Karten kaufen!`
        : `Hand auf 5 Karten aufgef\u00fcllt.<br>Nutze den Shop f\u00fcr bis zu 7 Karten!`;

    slot.innerHTML = `
        <div class="income-overlay-content">
            <h2 style="color:#f28c28; margin-bottom:5px;">\ud83d\udcb0 EINKOMMEN</h2>
            <p style="opacity:0.7; margin-bottom:20px;">Runde ${state.round_number}</p>

            ${tableHtml}

            <p style="font-size:0.9rem; margin-bottom:25px; color:#aaa;">
                ${infoText}
            </p>

            <button class="phase-btn phase-btn--primary" style="width:100%; padding:16px; font-size:1.2rem;" onclick="document.getElementById('card-overlay').classList.remove('active')">
                Alles klar!
            </button>
        </div>
    `;
    this.isIncomeActive = true;
    overlay.classList.add('active');
    gameSounds.play('gain');

    const okBtn = slot.querySelector('button');
    if (okBtn) {
        okBtn.onclick = () => {
            console.log('[INTRO] Income overlay OK clicked | drawQueue=' + this.drawQueue.length + ' isDrawing=' + this.isDrawing);
            overlay.classList.remove('active');
            this.isIncomeActive = false;
            this.pendingIncomeState = null;
            if (!this.isDrawing) this._processDrawQueue();
        };
    }
  }

  /**
   * @param {Function} [onDismiss] Wird genau einmal aufgerufen, wenn das
   *   Overlay tatsaechlich geschlossen ist — egal ob durch Tippen oder durch
   *   den Timer. Vorher lief der Folgedialog ueber einen parallelen Timer mit
   *   derselben Dauer; beide Overlays lagen dann uebereinander.
   */
  _showPhaseOverlay(title, msg, duration = 3500, onDismiss = null) {
    const overlay = document.createElement('div');
    overlay.className = 'phase-overlay';
    overlay.innerHTML = `
      <div class="phase-overlay-content">
        <div class="phase-overlay-title">${this._esc(title)}</div>
        <div class="phase-overlay-msg">${this._esc(msg)}</div>
        <div class="phase-overlay-hint">Tippe zum Fortfahren...</div>
      </div>
    `;
    document.body.appendChild(overlay);
    setTimeout(() => overlay.classList.add('active'), 10);

    let erledigt = false;
    const dismiss = () => {
      if (erledigt) return;
      erledigt = true;
      overlay.classList.remove('active');
      setTimeout(() => {
        overlay.remove();
        if (typeof onDismiss === 'function') onDismiss();
      }, 500);
    };

    overlay.onclick = dismiss;
    // Auto-dismiss after specified duration if not clicked
    setTimeout(dismiss, duration);
  }

  _renderFullCard(card) {
     const textHtml = (card.text || []).map(t => `<p>${this._esc(t)}</p>`).join('');
     const color = this._getCategoryColor(card.category);
     return `
       <div class="card card--full" style="border-color: ${color}; box-shadow: 0 0 30px ${color}44">
         <div class="card-content">
           <div class="card-category" style="color: ${color}">${this._esc(card.category)}</div>
           <div class="card-title">${this._esc(card.title)}</div>
           <div class="card-body">${textHtml}</div>
           <div class="card-footer">${this._esc(card.footer || '')}</div>
         </div>
       </div>
     `;
  }

  _getCategoryColor(cat) {
    const colors = {
      'DEFENSE': '#6bcf63',
      'TOOL': '#1a1aff',
      'EVENT': '#f45b5b',
      'INSIDER': '#f2c94c',
      'MANAGEMENT': '#9ef014',
      'APT_TOOLS': '#ff4b81',
      'APT_TARGET': '#ffdf6b'
    };
    return colors[cat] || '#ffffff';
  }

  // ── PRIVATE HELPERS ────────────────────────────

  _triggerRoundSummary(state, team) {
    if (state.phase !== 'CLEANUP') return '';
    const overlay = document.getElementById('round-summary-overlay');
    if (!overlay || overlay.classList.contains('active')) return '';

    const content = document.getElementById('round-summary-content');
    if (content) {
      content.innerHTML = this._renderRoundSummary(state, team);
      overlay.classList.add('active');
      overlay.setAttribute('aria-hidden', 'false');
    }
    return '';
  }

  _renderRoundSummary(state, team) {
    const log = state.log || [];
    const round = state.round_number;

    // Find current round's log entries:
    // Look backwards for the last "Budget-Phase" marker to find round start
    let roundStartIdx = 0;
    const budgetKeyword = STRINGS.phases.BUDGET.title; // "Einkommen"
    
    for (let i = log.length - 1; i >= 0; i--) {
      const msg = log[i].message || '';
      if (msg.includes('Budget-Phase') || msg.includes(budgetKeyword)) {
        roundStartIdx = i;
        break;
      }
    }
    const roundLog = log.slice(roundStartIdx);

    // Categorize entries
    const income = [];
    const purchases = [];
    const cardsPlayed = [];
    const counters = [];
    const other = [];

    const keywords = STRINGS.log_keywords;

    for (const entry of roundLog) {
      const m = entry.message || '';
      const t = entry.entry_type || '';
      
      if (t === 'system' && (m.includes(keywords.budget) || m.includes(budgetKeyword))) {
        income.push(entry);
      } else if (keywords.buy.some(k => m.includes(k))) {
        purchases.push(entry);
      } else if (t === 'defense' || keywords.counter.some(k => m.includes(k))) {
        counters.push(entry);
      } else if (keywords.play.some(k => m.includes(k))) {
        cardsPlayed.push(entry);
      } else if (!keywords.ignore.some(k => m.includes(k))) {
        other.push(entry);
      }
    }

    // Points overview
    const socPoints = this._getTeamPoints(state.players, 'SOC');
    const aptPoints = this._getTeamPoints(state.players, 'APT');
    const targetStage = state.apt_target ? state.apt_target.current_stage : 0;

    const renderSection = (title, icon, entries) => {
      if (entries.length === 0) return '';
      return `
        <div class="rs-section">
          <div class="rs-section-title">${icon} ${title}</div>
          <ul class="rs-list">
            ${entries.map(e => `<li class="rs-entry rs-entry--${e.entry_type}">${this._esc(e.message)}</li>`).join('')}
          </ul>
        </div>
      `;
    };

    return `
      <section class="round-summary round-summary--${team}">
        <div class="rs-header">
          <span class="rs-header-title">Rundenbericht \u2013 Runde ${round}</span>
        </div>

        <div class="rs-scores" style="margin-bottom: 20px;">
          <div class="rs-score rs-score--soc" style="padding: 6px 12px;">
            <span class="rs-score-label" style="font-size: 0.7rem;">SOC</span>
            <span class="rs-score-value" style="font-size: 1.1rem;">${socPoints}</span>
          </div>
          <div class="rs-score rs-score--apt" style="padding: 6px 12px;">
            <span class="rs-score-label" style="font-size: 0.7rem;">APT</span>
            <span class="rs-score-value" style="font-size: 1.1rem;">${aptPoints}</span>
          </div>
          ${state.apt_target ? `
            <div class="rs-score rs-score--stage" style="padding: 6px 12px;">
              <span class="rs-score-label" style="font-size: 0.7rem;">APT Stage</span>
              <span class="rs-score-value" style="font-size: 1.1rem;">${targetStage}</span>
            </div>
          ` : ''}
        </div>

        <div style="overflow-x: hidden;">
          ${renderSection('Einkommen', '&#128176;', income)}
          ${renderSection('Einkäufe', '&#128722;', purchases)}
          ${renderSection('Gespielte Karten & Effekte', '&#9889;', cardsPlayed)}
          ${renderSection('Konter', '&#128737;', counters)}
          ${renderSection('Sonstiges', '&#128196;', other)}
        </div>

        <div style="margin-top: 30px; padding-bottom: 10px;">
          <button class="phase-btn phase-btn--primary" 
                  onclick="document.getElementById('round-summary-overlay').classList.remove('active');" 
                  style="width: 100%; padding: 16px; font-size: 1.1rem; box-shadow: 0 0 15px rgba(242,136,40,0.4);">
            Verstanden - Weiter zur nächsten Runde
          </button>
        </div>
      </section>
    `;
  }

  _renderHandWithDiscard(hand, needsDiscard) {
    const visibleHand = hand.filter(c => !this.pendingRevelation.has(c.instance_id));
    if (!needsDiscard) {
      return `<div class="mini-grid">${visibleHand.map(c => {
        const prevHand = (this.prevState && this.prevState.temp_hand) ? this.prevState.temp_hand : [];
        const isNew = !prevHand.some(pc => pc.instance_id === c.instance_id);
        return this.renderMiniCard(c, isNew);
      }).join('')}</div>`;
    }
    const excess = visibleHand.length - 7;
    return `
      <p style="color:#ff4444;text-align:center;font-weight:700;margin:4px 0;">
        ${STRINGS.buttons.discard_select} (${excess}):
      </p>
      <div class="mini-grid" id="discard-grid">
        ${visibleHand.map(c => `
          <button class="mini-card ${(c.category || '').toLowerCase().replace(/[_ ]/g, '')}"
                  data-instance-id="${c.instance_id}"
                  style="position:relative;cursor:pointer;">
            <div class="mini-card-header">
              <img src="icons/${this._esc(c.icon || 'tool.png')}" class="mini-card-icon" alt="">
              <span>${this._esc(c.category || '')}</span>
            </div>
            <div class="mini-card-title">${this._esc(c.title || '')}</div>
            <div class="mini-card-cost">${c.cost != null ? (c.cost < 0 ? 'Wert: +' + Math.abs(c.cost) : 'Kosten: ' + c.cost) : ''}</div>
            <div class="discard-check" style="display:none;position:absolute;top:4px;right:4px;background:#ff4444;color:#fff;border-radius:50%;width:24px;height:24px;text-align:center;line-height:24px;font-weight:900;">\u2717</div>
          </button>
        `).join('')}
      </div>
      <button class="phase-btn phase-btn--primary" id="discard-confirm-btn"
              style="width:100%;padding:14px;font-size:1.1rem;margin-top:8px;opacity:0.5;"
              disabled data-need="${excess}">
        ${STRINGS.buttons.confirm_discard} (0/${excess})
      </button>
    `;
  }
  _renderIncomeBreakdown(state, team) {
    if (state.phase !== 'BUDGET') return '';
    if (state.round_number === 1) return '';
    const sources = state.income_breakdown || [];
    if (sources.length === 0) return '';
    const total = sources.reduce((s, e) => s + e.amount, 0);
    return `
      <div class="income-breakdown income-breakdown--${team}">
        <div class="income-breakdown-title">Einkommens\u00fcbersicht</div>
        <ul class="income-breakdown-list">
          ${sources.map(s => `
            <li class="income-breakdown-item">
              <span>${this._esc(s.label)}</span>
              <span class="income-breakdown-amount">+${s.amount}</span>
            </li>
          `).join('')}
        </ul>
        <div class="income-breakdown-total">
          <span>Gesamt</span>
          <span class="income-breakdown-amount">+${total}</span>
        </div>
      </div>
    `;
  }

  _renderPhaseInfobox(phase, team, state) {
    const infos = {
      'BUDGET': STRINGS.phases.BUDGET,
      'SHOP':   STRINGS.phases.SHOP,
      'ACTION': STRINGS.phases.ACTION,
      'CLEANUP':STRINGS.phases.CLEANUP,
    };

    // Override with sub-phase specific info during ACTION
    if (phase === 'ACTION' && state) {
      const subPhase = (state.stats || {}).sub_phase;
      const isSOC = team === 'soc';
      const subInfos = {
        'a': isSOC
          ? STRINGS.actions.soc_hidden
          : { icon: STRINGS.actions.soc_hidden.icon, title: STRINGS.actions.soc_hidden.wait, text: STRINGS.actions.soc_hidden.wait_text },
        'b': isSOC
          ? { icon: STRINGS.actions.apt_attack.icon, title: STRINGS.actions.apt_attack.wait, text: STRINGS.actions.apt_attack.wait_text }
          : STRINGS.actions.apt_attack,
        'c': (() => {
          let reactText = STRINGS.actions.soc_react.text;
          const pa = (state.pending_actions || []).find(a => a.action_type === 'APT_ATTACK');
          if (pa && pa.data && pa.data.card) {
            reactText = `Reagiere auf: <strong style="color:#ff4b81;">${this._esc(pa.data.card.title)}</strong><br><small>${this._esc(pa.data.card.text[0] || '')}</small>`;
          }
          return isSOC
            ? { ...STRINGS.actions.soc_react, text: reactText }
            : { icon: STRINGS.actions.soc_react.icon, title: STRINGS.actions.soc_react.wait, text: STRINGS.actions.soc_react.wait_text };
        })(),
        'd': STRINGS.actions.resolve,
      };
      if (subPhase && subInfos[subPhase]) {
        infos['ACTION'] = subInfos[subPhase];
      }
    }

    const info = infos[phase];
    if (!info) return '';

    // Drop Zone inclusion during ACTION phase for the active player
    let dropZone = '';
    const isSOC = team === 'soc';
    const subPhase = (state.stats || {}).sub_phase;
    const canPlay = (phase === 'ACTION' && ((subPhase === 'a' && isSOC) || (subPhase === 'b' && !isSOC) || (subPhase === 'c' && isSOC)));
    
    if (canPlay) {
      dropZone = `
        <div class="drop-zone" 
             ondragover="window.gameRenderer.handleDragOver(event)" 
             ondragleave="window.gameRenderer.handleDragLeave(event)" 
             ondrop="window.gameRenderer.handleDrop(event)">
          <span class="drop-zone-icon">📥</span>
          Karte hierher ziehen zum Spielen
        </div>
      `;
    }

    return `
      <div class="phase-infobox phase-infobox--${team}">
        <span class="phase-infobox-icon">${info.icon}</span>
        <div>
          <div class="phase-infobox-title">${info.title}</div>
          <div class="phase-infobox-text">${info.text}</div>
        </div>
      </div>
      ${dropZone}
    `;
  }

  _renderAdvanceButton(state) {
    // Spectators cannot advance phases — hide the button entirely
    if (state.is_spectator) return '';

    const phase = state.phase;
    const my = state.my_player;
    const iAmReady = my.phase_ready;

    // Check if opponent is ready
    const myRole = my.switched_to_apt ? 'APT' : my.role;
    const opponentRoles = myRole === 'SOC' ? ['APT'] : ['SOC'];
    const opponents = (state.players || []).filter(p => opponentRoles.includes(p.role) && p.id !== my.id);
    const opponentReady = opponents.length > 0 && opponents.every(p => p.phase_ready);

    const labels = {
      'SETUP': 'Spiel starten \u25B6',
      'BUDGET': 'Weiter zum Event \u25B6',
      'EVENT': 'Weiter zur Action \u25B6',
      'SHOP': 'Einkauf beenden \u25B6',
      'ACTION': 'Zug beenden \u25B6',
      'CLEANUP': 'N\u00e4chste Runde \u25B6',
    };
    const label = labels[phase] || 'Weiter \u25B6';
    


    const hasPendingDice = (state.pending_actions || []).some(a => a.action_type === 'dice_roll' && !a.resolved);

    let opponentHint = '';
    if (opponentReady && !iAmReady && !hasPendingDice) {
      opponentHint = `<div class="phase-ready-hint phase-ready-hint--waiting">Gegner wartet auf dich!</div>`;
    } else if (iAmReady && !opponentReady) {
      opponentHint = `<div class="phase-ready-hint">Warte auf Gegner…</div>`;
    }
    
    // Turn restrictions
    let isMyTurn = true;
    if (phase === 'ACTION') {
      const sub = (state.stats || {}).sub_phase || 'a';
      const myRole = state.my_player.switched_to_apt ? 'APT' : state.my_player.role;
      if (sub === 'a' && myRole !== 'SOC') isMyTurn = false;
      if (sub === 'b' && myRole !== 'APT') isMyTurn = false;
      if (sub === 'c' && myRole !== 'SOC') isMyTurn = false;
    }

    const btnDisabled = iAmReady || (phase === 'EVENT' && hasPendingDice) || !isMyTurn;
    let btnClass = 'phase-btn';
    if (btnDisabled) {
        btnClass += ' phase-btn--disabled';
    } else {
        btnClass += ' phase-btn--primary action-btn--prominent';
    }
    let btnLabel = label;
    
    if (iAmReady) {
      btnLabel = '\u2705 Bereit \u2013 warte auf Gegner\u2026';
    } else if (hasPendingDice) {
      btnLabel = 'Warten auf W\u00fcrfelwurf...';
    } else if (!isMyTurn) {
      // CLEARLY show who we are waiting for
      const sub = (state.stats || {}).sub_phase || 'a';
      if (sub === 'a') btnLabel = 'Warten auf SOC (Vorbereitung)...';
      else if (sub === 'b') btnLabel = 'Warten auf APT (Angriff)...';
      else if (sub === 'c') btnLabel = 'Warten auf SOC (Reaktion)...';
      else btnLabel = 'Warte auf Gegner...';
    } else if (phase === 'ACTION') {
        // Custom interactive labels for the ACTIVE player
        const sub = (state.stats || {}).sub_phase || 'a';
        const myRole = state.my_player.switched_to_apt ? 'APT' : state.my_player.role;
        if (sub === 'c' && myRole === 'SOC') btnLabel = 'Passen (Keine Reaktion) \u25B6';
        if (sub === 'b' && myRole === 'APT') btnLabel = 'Angriff beenden \u25B6';
        if (sub === 'a' && myRole === 'SOC') btnLabel = 'Vorbereitung beenden \u25B6';
    }
    const btnClick = btnDisabled ? '' : 'onclick="window.gameAPI.advancePhase()"';

    return `
      <div style="margin:16px 0;text-align:center;">
        ${opponentHint}
        <button class="${btnClass}" style="width:100%;padding:16px;font-size:1.1rem;font-weight:700;"
                ${btnClick}>${btnLabel}</button>
        <button style="margin-top:12px;background:none;border:1px solid #ff4444;color:#ff4444;padding:10px 24px;border-radius:8px;cursor:pointer;font-size:0.9rem;"
                onclick="if(confirm('${STRINGS.buttons.confirm_end}')) window.gameAPI.endGame()">${STRINGS.buttons.end_game}</button>
      </div>
    `;
  }

  _renderActionButtons() {
    // Pass action during sub_phase "c" is handled by _renderAdvanceButton
    return '';
  }



  /**
   * index.html traegt statisch den Lobby-Titel. Seit dem Umbau auf die
   * Single-Page-App gilt der fuer jeden Bildschirm — im Tab-Wechsel auf dem
   * Handy sieht man dadurch nie, in welchem Spiel oder welcher Runde man ist.
   */
  _updateDocumentTitle(state) {
    const marke = 'SOC-PANIC';
    let titel = marke + ' – Lobby';

    if (state.phase === 'GAME_OVER') {
      const my = state.my_player;
      const myRole = my ? my.role : '';
      const isSpectator = myRole === 'SPECTATOR' || myRole === 'GM' || myRole === 'CYREM';
      if (isSpectator || !myRole) {
        titel = `${state.winner} gewinnt · ${marke}`;
      } else {
        const myTeam = my.switched_to_apt ? 'APT' : myRole.replace(/_LLM$/, '');
        titel = `${state.winner === myTeam ? 'Sieg' : 'Niederlage'} · ${marke}`;
      }
    } else if (state.status !== 'LOBBY' && state.phase !== 'LOADING' && state.round_number) {
      const my = state.my_player;
      const myRole = my ? my.role.replace(/_LLM$/, '') : '';
      const seite = myRole ? ` · ${myRole}` : '';
      titel = `Runde ${state.round_number}${seite} · ${marke}`;
    }

    if (document.title !== titel) {
      document.title = titel;
    }
  }

  _getTeamPoints(players, role) {
    // Spiegelt WinChecker::baseRole(): APT_LLM/SOC_LLM gehoeren zu ihrer
    // Basisseite, uebergelaufene SOC-Spieler zaehlen fuer das APT-Team.
    return (players || []).filter(p => {
      const team = p.switched_to_apt ? 'APT' : String(p.role || '').replace(/_LLM$/, '');
      return team === role;
    }).reduce((sum, p) => sum + p.points, 0);
  }

  _fmt(str, map) {
    if (!str) return '';
    let res = str;
    for (const [k, v] of Object.entries(map || {})) {
      res = res.replace(new RegExp(`\\{${k}\\}`, 'g'), v);
    }
    return res;
  }

  _esc(str) {
    if (!str) return '';
    const div = document.createElement('div');
    div.textContent = String(str);
    return div.innerHTML;
  }

  _initOverlayListeners(phase, playerPoints) {
    const overlay = document.getElementById('card-overlay');
    if (!overlay) return;

    const slot = overlay.querySelector('.overlay-card-slot');
    const closeBtn = overlay.querySelector('.overlay-close');
    const fullCards = document.getElementById('full-cards');
    const canPlay = phase === 'ACTION';

    const allMiniCards = Array.from(document.querySelectorAll('.mini-grid .mini-card[data-card-id]'));
    const hasDropZone = !!document.querySelector('.drop-zone');

    allMiniCards.forEach((btn, index) => {
      // Enable drag-and-drop only when a drop zone is present
      if (hasDropZone) {
        btn.draggable = true;
        btn.ondragstart = (e) => window.gameRenderer.handleDragStart(e);
        btn.ondragend = (e) => window.gameRenderer.handleDragEnd(e);
      }

      btn.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        gameSounds.play('click');
        this._showCardOverlay(index, allMiniCards, phase, playerPoints, window.lastState);
      });
    });

    if (closeBtn) {
      closeBtn.onclick = (e) => {
        e.stopPropagation();
        overlay.classList.remove('active');
        overlay.setAttribute('aria-hidden', 'true');
      };
    }

    // Swipe Support
    let touchStartX = 0;
    let touchEndX = 0;

    overlay.onmousedown = (e) => { touchStartX = e.screenX; };
    overlay.onmouseup = (e) => {
        touchEndX = e.screenX;
        handleGesture();
    };

    overlay.ontouchstart = (e) => { touchStartX = e.changedTouches[0].screenX; };
    overlay.ontouchend = (e) => {
        touchEndX = e.changedTouches[0].screenX;
        handleGesture();
    };

    const handleGesture = () => {
        const threshold = 50;
        const currentIndex = parseInt(overlay.getAttribute('data-current-index') || '0', 10);
        if (touchEndX < touchStartX - threshold) {
            // Swipe Left -> Next
            const nextIndex = (currentIndex + 1) % allMiniCards.length;
            this._showCardOverlay(nextIndex, allMiniCards, phase, playerPoints, window.lastState);
        }
        if (touchEndX > touchStartX + threshold) {
            // Swipe Right -> Prev
            const prevIndex = (currentIndex - 1 + allMiniCards.length) % allMiniCards.length;
            this._showCardOverlay(prevIndex, allMiniCards, phase, playerPoints, window.lastState);
        }
    };

    overlay.addEventListener('click', (e) => {
      if (e.target === overlay) {
        overlay.classList.remove('active');
        overlay.setAttribute('aria-hidden', 'true');
      }
    });

    // Panel toggles
    document.querySelectorAll('.panel-collapsible .panel-toggle').forEach(toggle => {
      toggle.addEventListener('click', () => {
        toggle.closest('.panel-collapsible').classList.toggle('collapsed');
      });
    });

    // Discard selection
    this._initDiscardListeners();
  }

  _initListeners(state) {
    window.lastState = state;
    this._initOverlayListenersOnce();
    this._initDiscardListeners();
  }

  _initOverlayListenersOnce() {
    if (this._overlayInitialized) return;
    this._initOverlaySwipeListeners();
    this._overlayInitialized = true;
  }

  _renderEventArea(state) {
    const eventCard = (state.stats || {}).current_event_card;
    if (!eventCard) return '';
    
    return `
      <section class="panel panel--gm" style="margin-top:20px; border-style: dashed;">
        <div class="panel-title">&#127922; Aktuelles Ereignis</div>
        <div style="display:flex; justify-content:center; padding:10px 0;">
          ${this.renderFullCard(eventCard)}
        </div>
        ${this._renderDiceRollUI(state, eventCard)}
      </section>
    `;
  }

  _renderDiceRollUI(state, card) {
    if (!card.dice_effect) return '';
    // Check if there is a pending dice roll
    const pa = (state.pending_actions || []).find(a => a.action_type === 'dice_roll' && !a.resolved);
    
    // Safety: if no pending action exists, we definitely aren't rolling anymore
    if (!pa) window.rollingDice = false;

    if (!pa || window.rollingDice) return '';

    const my = state.my_player;
    const canRoll = pa.data.played_by === String(my.id) || pa.data.played_by === null;

    return `
      <div class="dice-roll-ui" style="text-align:center; padding:10px; border-top: 1px solid #444;">
        <p>${STRINGS.notifications.dice_roll_req}</p>
        ${canRoll
          ? `<button class="phase-btn phase-btn--primary" id="event-roll-btn" onclick="this.disabled=true; this.textContent='Wird gewürfelt...'; window.gameRenderer.showDiceOverlay()">\u{1F3B2} ${STRINGS.buttons.roll_dice}</button>`
          : `<button class="phase-btn phase-btn--disabled">${STRINGS.notifications.opponent_rolling}</button>`
        }
      </div>
    `;
  }

  showDiceOverlay() {
    const overlay = document.getElementById('card-overlay');
    if (!overlay) return;
    const slot = overlay.querySelector('.overlay-card-slot');
    if (!slot) return;

    slot.innerHTML = `
      <div class="dice-overlay">
        <h2 class="dice-overlay-title">\u{1F3B2} ${STRINGS.notifications.rolling_dice}</h2>
        <div class="dice-scene">
          <div class="dice-cube" id="dice-cube">
            <div class="dice-face dice-face--1"><span>\u2680</span></div>
            <div class="dice-face dice-face--2"><span>\u2681</span></div>
            <div class="dice-face dice-face--3"><span>\u2682</span></div>
            <div class="dice-face dice-face--4"><span>\u2683</span></div>
            <div class="dice-face dice-face--5"><span>\u2684</span></div>
            <div class="dice-face dice-face--6"><span>\u2685</span></div>
          </div>
        </div>
        <button class="phase-btn phase-btn--primary" style="width:100%;margin-top:16px;padding:16px;font-size:1.2rem;" id="roll-dice-btn">\u{1F3B2} ${STRINGS.notifications.roll_now}</button>
      </div>
    `;
    overlay.classList.add('active');

    const rollBtn = document.getElementById('roll-dice-btn');
    if (rollBtn) {
      rollBtn.addEventListener('click', () => {
        rollBtn.disabled = true;
        rollBtn.textContent = STRINGS.buttons.rolling;
        rollBtn.disabled = true;
        const cube = document.getElementById('dice-cube');
        gameSounds.play('dice_roll');
        if (cube) {
          cube.classList.add('dice-rolling');
        }
        // Ohne Fehlerbehandlung blieb der Button fuer immer auf "Wird
        // geworfen..." stehen, sobald der Server den Wurf ablehnt (z. B.
        // "Kein ausstehender Wuerfelwurf" nach einem bereits aufgeloesten
        // Event). Das war eine harte Sackgasse, nur ein Reload half.
        const restore = () => {
          window.rollingDice = false;
          if (cube) cube.classList.remove('dice-rolling');
          if (document.body.contains(rollBtn)) {
            rollBtn.textContent = STRINGS.buttons.roll_dice;
            rollBtn.disabled = false;
          }
        };
        let settled = false;
        const settleOnce = () => {
          if (settled) return;
          settled = true;
          restore();
        };
        // Fallback, falls die Antwort ganz ausbleibt.
        const watchdog = setTimeout(settleOnce, 10000);
        Promise.resolve(window.gameAPI.resolveDice())
          .then((ok) => {
            clearTimeout(watchdog);
            if (ok === false) {
              // Server hat den Wurf abgelehnt — Button zurueck in den
              // bedienbaren Zustand, sonst haengt das Spiel.
              settleOnce();
              return;
            }
            // Bei Erfolg uebernimmt renderDiceResult die Anzeige; der Button
            // wird ohnehin neu gerendert. Nur den Rolling-Zustand aufloesen.
            settled = true;
            window.rollingDice = false;
          })
          .catch((err) => {
            clearTimeout(watchdog);
            console.error('Wuerfelwurf fehlgeschlagen:', err);
            settleOnce();
          });
      });
    }
  }

  _initDiscardListeners() {
    const grid = document.getElementById('discard-grid');
    const btn = document.getElementById('discard-confirm-btn');
    if (!grid || !btn) return;

    const need = parseInt(btn.getAttribute('data-need') || '0', 10);
    const selected = new Set();

    grid.querySelectorAll('.mini-card').forEach(card => {
      card.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        gameSounds.play('click');
        const id = card.getAttribute('data-instance-id');
        const check = card.querySelector('.discard-check');
        if (selected.has(id)) {
          selected.delete(id);
          card.style.outline = '';
          if (check) check.style.display = 'none';
        } else if (selected.size < need) {
          selected.add(id);
          card.style.outline = '3px solid #ff4444';
          if (check) check.style.display = 'block';
        }
        btn.textContent = STRINGS.buttons.confirm_discard + ' (' + selected.size + '/' + need + ')';
        btn.disabled = selected.size !== need;
        btn.style.opacity = selected.size === need ? '1' : '0.5';
      });
    });

    btn.addEventListener('click', () => {
      if (selected.size === need) {
        gameSounds.play('discard');
        window.gameAPI.discard(Array.from(selected));
      }
    });
  }

  _initTimer() {
    const display = document.querySelector('.timer-display');
    const startBtn = document.querySelector('.timer-btn--start');
    const pauseBtn = document.querySelector('.timer-btn--pause');
    const resetBtn = document.querySelector('.timer-btn--reset');

    const render = () => {
      if (!display) return;
      const m = Math.floor(this.timerSeconds / 60);
      const s = this.timerSeconds % 60;
      display.textContent = String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
      display.classList.toggle('warning', this.timerSeconds <= 30);
    };

    if (startBtn) {
        startBtn.onclick = () => {
          if (this.timerRunning) return;
          this.timerRunning = true;
          this.timerInterval = setInterval(() => {
            if (this.timerSeconds > 0) { 
                this.timerSeconds--; 
                render(); 
                if (this.timerSeconds === 0) {
                  if (window.gameSounds) window.gameSounds.play('notification');
                  this._showPhaseOverlay("ZEIT ABGELAUFEN!", "Die Zeit für diesen Zug ist vorbei.");
                }
            } else { 
                clearInterval(this.timerInterval); 
                this.timerRunning = false; 
            }
          }, 1000);
        };
    }
    
    if (pauseBtn) {
        pauseBtn.onclick = () => { 
            clearInterval(this.timerInterval); 
            this.timerRunning = false; 
        };
    }
    
    if (resetBtn) {
        resetBtn.onclick = () => { 
            clearInterval(this.timerInterval); 
            this.timerRunning = false; 
            this.timerSeconds = 180; 
            render(); 
        };
    }
    
    render();
  }

  _initOverlaySwipeListeners() {
    const overlay = document.getElementById('card-overlay');
    if (!overlay) return;

    let touchStartX = 0;
    overlay.addEventListener('touchstart', e => { touchStartX = e.changedTouches[0].screenX; }, {passive: true});
    overlay.addEventListener('touchend', e => {
      const touchEndX = e.changedTouches[0].screenX;
      if (touchEndX < touchStartX - 50) this._navigateOverlay(1);
      if (touchEndX > touchStartX + 50) this._navigateOverlay(-1);
    }, {passive: true});

    const closeBtn = overlay.querySelector('.overlay-close');
    if (closeBtn) {
      closeBtn.onclick = () => {
        overlay.classList.remove('active');
      };
    }
  }

  _navigateOverlay(direction) {
    const overlay = document.getElementById('card-overlay');
    const currentIndex = parseInt(overlay.getAttribute('data-current-index') || '0', 10);
    const all = document.querySelectorAll('.mini-card');
    if (all.length === 0) return;
    
    let nextIndex = currentIndex + direction;
    if (nextIndex < 0) nextIndex = all.length - 1;
    if (nextIndex >= all.length) nextIndex = 0;
    
    const nextBtn = all[nextIndex];
    if (nextBtn && window.lastState) {
       this._showCardOverlay(nextIndex, Array.from(all), window.lastState.phase, window.lastState.my_player.points, window.lastState);
    }
  }

  async _loadScenarioGrid() {
    try {
      const scenarios = await window.gameAPI.getCyremScenarios();
      const grid = document.getElementById('scenario-grid');
      if (!grid) return;
      grid.innerHTML = scenarios.map(s => `
        <div class="scenario-card" onclick="window.gameAPI.selectScenario('${s.id}')">
          <div class="scenario-card-title">${this._esc(s.title)}</div>
          <div class="scenario-card-desc">${this._esc((s.scenario || [])[0] || '')}</div>
        </div>
      `).join('');
    } catch (e) { /* scenarios not loaded */ }
  }

  _showCardOverlay(index, allMiniCards, phase, playerPoints, state) {
    const overlay = document.getElementById('card-overlay');
    const slot = overlay.querySelector('.overlay-card-slot');
    const subPhase = (state.stats || {}).sub_phase;
    const isSOC = state.my_player.role === 'SOC' && !state.my_player.switched_to_apt;
    const isAPT = state.my_player.role === 'APT' || state.my_player.switched_to_apt;

    const btn = allMiniCards[index];
    if (!btn) return;
    
    const cardId = btn.getAttribute('data-card-id');
    const original = document.getElementById(cardId);
    if (!original) return;
    
    if (slot) {
      slot.innerHTML = '';
      slot.appendChild(original.cloneNode(true));

      const instanceId = btn.getAttribute('data-instance-id');
      const cardCost = parseInt(btn.getAttribute('data-cost') || '0', 10);
      
      if (instanceId) {
        if (phase === 'ACTION') {
            if (subPhase === 'a' && isSOC) {
                const cat = (btn.getAttribute('data-category') || '').toUpperCase().replace(/ /g, '_');
                if (cat === 'DEFENSE' || cat === 'TOOL' || cat === 'MANAGEMENT') {
                    // In Phase 3a, SOC MUST play cards facedown.
                    const fdBtn = document.createElement('button');
                    fdBtn.className = 'phase-btn phase-btn--primary';
                    fdBtn.style.cssText = 'width:100%;margin-top:12px;padding:14px;';
                    fdBtn.textContent = '\ud83d\udc41 ' + STRINGS.buttons.play_facedown;
                    fdBtn.onclick = () => {
                       gameSounds.play('play');
                       window.gameAPI.playCardFacedown(instanceId);
                       overlay.classList.remove('active');
                    };
                    slot.appendChild(fdBtn);
                } else {
                    const hint = document.createElement('div');
                    hint.className = 'play-disabled-hint';
                    hint.textContent = 'Diese Karte kann in Phase 3a nicht gespielt werden.';
                    slot.appendChild(hint);
                }
            } else if (subPhase === 'c' && isSOC) {
                // Check if this card belongs to facedown cards (via attribute)
                const isFacedown = btn.closest('.panel--soc') && btn.closest('.panel--soc').querySelector('.panel-title').textContent.includes('Verdeckte');
                
                if (isFacedown) {
                    const actBtn = document.createElement('button');
                    actBtn.className = 'phase-btn phase-btn--primary';
                    actBtn.style.cssText = 'width:100%;margin-top:12px;padding:14px;';
                    actBtn.textContent = '\u26A1 ' + STRINGS.buttons.activate;
                    actBtn.onclick = () => {
                       gameSounds.play('play');
                       window.gameAPI.activateFacedownCard(instanceId);
                       overlay.classList.remove('active');
                    };
                    slot.appendChild(actBtn);
                } else {
                    this._addPlayButton(slot, instanceId, playerPoints, cardCost, overlay);
                }
           } else if (subPhase === 'b' && isAPT) {
                // APT ATTACK
                this._addPlayButton(slot, instanceId, playerPoints, cardCost, overlay);
           } else {
                const hint = document.createElement('div');
                hint.className = 'play-disabled-hint';
                hint.textContent = STRINGS.notifications.opponent_rolling; // Reuse waiting string
                slot.appendChild(hint);
           }
        } else {
          const hint = document.createElement('div');
          hint.className = 'play-disabled-hint';
          hint.textContent = STRINGS.phases.ACTION.description;
          slot.appendChild(hint);
        }
      }
    }
    overlay.setAttribute('data-current-index', index);
    overlay.classList.add('active');
  }

  _addPlayButton(slot, instanceId, playerPoints, cardCost, overlay) {
    if (cardCost > 0 && playerPoints < cardCost) {
      const hint = document.createElement('div');
      hint.className = 'play-disabled-hint';
      hint.textContent = `Nicht genug Punkte (${playerPoints}/${cardCost})`;
      slot.appendChild(hint);
    } else {
      const playBtn = document.createElement('button');
      playBtn.className = 'phase-btn phase-btn--primary';
      playBtn.style.cssText = 'width:100%;margin-top:12px;padding:14px;font-size:1.1rem;';
      playBtn.textContent = '\u25B6 ' + STRINGS.buttons.play_card;
      playBtn.addEventListener('click', (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        gameSounds.play('play');
        window.gameAPI.playCard(instanceId);
        overlay.classList.remove('active');
      });
      slot.appendChild(playBtn);
    }
  }

  /**
   * Vorlagen fuer #full-cards. _showCardOverlay sucht die Vollkarte per
   * document.getElementById(data-card-id) und bricht still ab, wenn sie fehlt.
   * Verdeckte Karten standen hier nie drin — deshalb liess sich das Overlay
   * fuer sie nicht oeffnen und der "Aktivieren"-Button war unerreichbar.
   */
  /**
   * Sperrt das Scrollen der Seite, solange irgendein Overlay offen ist.
   * Die Overlays werden an vielen Stellen ein- und ausgeschaltet, deshalb
   * ein MutationObserver statt Aufrufe an jeder einzelnen Stelle.
   */
  /** Escape schliesst das Karten-Overlay. Vorher liess es sich nur durch
   *  einen Klick daneben schliessen, was auf dem Desktop wie eine Sackgasse
   *  wirkte. */
  _initEscapeToClose() {
    document.addEventListener('keydown', (e) => {
      if (e.key !== 'Escape') return;
      const offen = document.querySelector('.card-overlay.active');
      if (offen) {
        offen.classList.remove('active');
      }
    });
  }

  _initModalScrollLock() {
    const OFFEN = '.card-overlay.active, .draw-overlay.active, .phase-overlay.active, .turn-popup-overlay.active';
    const pruefen = () => {
      document.body.classList.toggle('modal-open', !!document.querySelector(OFFEN));
    };
    const start = () => {
      pruefen();
      new MutationObserver(pruefen).observe(document.body, {
        subtree: true,
        childList: true,
        attributes: true,
        attributeFilter: ['class'],
      });
    };
    if (document.body) {
      start();
    } else {
      document.addEventListener('DOMContentLoaded', start, { once: true });
    }
  }

  /** Vergleichswert fuer _renderActiveDefenses, damit der inkrementelle
   *  Pfad erkennt, wann sich dort etwas geaendert hat. */
  _activeDefenseSignatur(state) {
    const st = state.stats || {};
    return {
      def: st.active_defenses || null,
      mod: st.active_modifiers || null,
      neg: st.negate_next || null,
    };
  }

  _fullCardTemplates(state) {
    const my = state.my_player || {};
    const fd = ((state.stats || {}).facedown_cards || {})[String(my.id)] || [];
    const played = (state.players || []).flatMap(p => p.played_cards || []);
    return [...(my.hand || []), ...fd, ...played]
      .map(c => this.renderFullCard(c))
      .join('');
  }

  _renderFacedownCards(state) {
    const fd = (state.stats || {}).facedown_cards || {};
    const myId = String(state.my_player.id);
    const myCards = fd[myId] || [];
    if (myCards.length === 0) return '';
    
    return `
      <section class="panel panel--soc">
        <div class="panel-title">Verdeckte Karten (${myCards.length})</div>
        <div class="mini-grid">
          ${myCards.map(c => {
            const prevFD = (this.prevState && this.prevState.stats && this.prevState.stats.facedown_cards) ? this.prevState.stats.facedown_cards[myId] || [] : [];
            const isNew = !prevFD.some(pc => pc.instance_id === c.instance_id);
            return this.renderMiniCard(c, isNew);
          }).join('')}
        </div>
      </section>
    `;
  }

  _renderPlayedCards(state) {
    const players = state.players || [];
    const allPlayed = [];
    players.forEach(p => {
        (p.played_cards || []).forEach(c => {
            allPlayed.push({ card: c, owner: p });
        });
    });

    if (allPlayed.length === 0) return '';

    return `
      <section class="panel panel--gm" style="margin-top:20px;">
        <div class="panel-title">&#127183; Aktionsbereich (Offene Karten)</div>
        <div class="mini-grid">
          ${allPlayed.map(item => this.renderMiniCard(item.card, false)).join('')}
        </div>
      </section>
    `;
  }

  checkTurnNotification(state) {
    const my = state.my_player;
    const phase = state.phase;
    const subPhase = (state.stats || {}).sub_phase;
    const round = state.round_number;
    
    // Create a signature to prevent duplicate popups for the same turn state
    const signature = `${round}-${phase}-${subPhase || ''}-${my.role}`;
    
    if (this._lastTurnSignature === signature) return;
    
    let title = '';
    let text = '';
    let icon = '';
    let isMyTurn = false;
    
    // Logic to determine if it's "My Turn" and what to show
    const isSOC = my.role === 'SOC' && !my.switched_to_apt;
    const isAPT = my.role === 'APT' || my.switched_to_apt;

    if (phase === 'SHOP') {
      isMyTurn = true;
      icon = '&#128722;';
      title = 'Einkaufsphase';
      text = 'Rüste dich aus! Kaufe Karten, um dich für die nächste Runde vorzubereiten.';
    } else if (phase === 'CLEANUP') {
      if (my.hand.length > 7) {
        isMyTurn = true;
        icon = '&#128465;';
        title = 'Aufräumen';
        text = `Du hast ${my.hand.length} Karten. Das Handlimit ist 7. Bitte wirf überschüssige Karten ab.`;
      }
    } else if (phase === 'ACTION') {
      if (subPhase === 'a') {
        isMyTurn = true;
        icon = '&#128737;';
        title = isSOC ? 'Dein Zug: Vorbereitung' : 'SOC Team ist am Zug';
        text = isSOC ? 'Lege Verteidigungskarten verdeckt ab.' : 'Warte, während SOC die Verteidigung vorbereitet.';
      } else if (subPhase === 'b') {
        isMyTurn = true;
        icon = '&#128128;';
        title = isAPT ? 'Dein Zug: Angriff' : 'APT Team ist am Zug';
        text = isAPT ? 'Spiele deine Angriffskarten aus!' : 'Warte auf den Angriff von APT.';
      } else if (subPhase === 'c') {
        isMyTurn = true;
        icon = '&#9889;';
        title = isSOC ? 'Dein Zug: Reaktion' : 'SOC Team ist am Zug';
        text = isSOC ? 'Reagiere auf den Angriff!' : 'Warte auf die Reaktion von SOC.';
      }
    } else if (phase === 'EVENT') {
      isMyTurn = true;
      icon = '&#9889;';
      title = 'Event Phase';
      text = 'Ein neues Ereignis tritt ein! Überprüfe die Auswirkungen.';
      
      const pa = (state.pending_actions || []).find(a => a.action_type === 'dice_roll' && !a.resolved);
      if (pa && (pa.data.played_by === String(my.id) || pa.data.played_by === null)) {
        icon = '&#127922;';
        title = 'Würfeln erforderlich!';
        text = 'Ein Ereignis verlangt einen Würfelwurf von dir.';
      }
    }

    if (isMyTurn) {
      // Only show popup if it's actually a CHANGE in turn sub-phase or phase
      this.showTurnPopup(title, text, icon, (subPhase === 'b' || phase === 'SHOP' && !isSOC) ? 'apt' : 'soc');
      this._lastTurnSignature = signature;
    }
  }

  showTurnPopup(title, text, icon, theme) {
    // Remove existing if any
    const existing = document.querySelector('.turn-popup-overlay');
    if (existing) existing.remove();

    const overlay = document.createElement('div');
    overlay.className = 'turn-popup-overlay';
    
    overlay.innerHTML = `
      <div class="turn-popup-modal turn-popup-modal--${theme}">
        <span class="turn-popup-icon">${icon}</span>
        <div class="turn-popup-title">${title}</div>
        <div class="turn-popup-desc">${text}</div>
        <button class="turn-popup-btn">Alles klar, los geht's!</button>
      </div>
    `;

    document.body.appendChild(overlay);

    // Animate in
    requestAnimationFrame(() => {
      overlay.classList.add('active');
    });

    const close = () => {
      overlay.classList.remove('active');
      setTimeout(() => overlay.remove(), 300);
    };

    overlay.querySelector('.turn-popup-btn').addEventListener('click', close);
  }

  checkDefenseNotification(state) {
    const log = state.log || [];
    if (log.length === 0) return;

    // Check for new defense logs
    const lastLog = log[log.length - 1];
    
    // Create a unique ID for this log entry to prevent duplicate popups
    // Using created + message as unique-ish ID
    const msgId = `${lastLog.created_at || ''}-${lastLog.message}`;
    
    if (this._lastDefenseMsgId === msgId) return;
    
    // Check if it is a defense log 
    // Backend sets entry_type="defense"
    if (lastLog.entry_type === 'defense') {
      this.showDefensePopup(lastLog.message);
      this._lastDefenseMsgId = msgId;
    }
  }

  showDefensePopup(text) {
    const overlay = document.createElement('div');
    overlay.className = 'turn-popup-overlay';
    
    overlay.innerHTML = `
      <div class="turn-popup-modal" style="border-color: #00C6A3; box-shadow: 0 20px 50px rgba(0, 198, 163, 0.3);">
        <span class="turn-popup-icon">&#128737;</span>
        <div class="turn-popup-title" style="background: linear-gradient(135deg, #00C6A3 0%, #66ffdb 100%); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent;">Abwehr erfolgreich!</div>
        <div class="turn-popup-desc" style="white-space: pre-wrap;">${this._esc(text)}</div>
        <button class="turn-popup-btn" style="background: linear-gradient(135deg, #00C6A3 0%, #009e82 100%); box-shadow: 0 4px 12px rgba(0, 198, 163, 0.4);">Weiter</button>
      </div>
    `;

    document.body.appendChild(overlay);

    requestAnimationFrame(() => overlay.classList.add('active'));

    const close = () => {
      overlay.classList.remove('active');
      setTimeout(() => overlay.remove(), 300);
    };

    overlay.querySelector('.turn-popup-btn').addEventListener('click', close);
  }

  // ── VFX & INTERACTIONS ──────────────────────────

  handleDragStart(e) {
    const cardId = e.target.closest('.mini-card').getAttribute('data-instance-id');
    e.dataTransfer.setData('text/plain', cardId);
    e.target.closest('.mini-card').classList.add('dragging');
  }

  handleDragEnd(e) {
    e.target.closest('.mini-card').classList.remove('dragging');
  }

  handleDragOver(e) {
    e.preventDefault();
    e.currentTarget.classList.add('drop-zone--active');
  }

  handleDragLeave(e) {
    e.currentTarget.classList.remove('drop-zone--active');
  }

  handleDrop(e) {
    e.preventDefault();
    e.currentTarget.classList.remove('drop-zone--active');
    const cardId = e.dataTransfer.getData('text/plain');
    if (cardId) {
      console.log('Drag-and-Drop: Playing card', cardId);
      // Optional: Add playing animation to the card element if still in DOM
      const cardEl = document.querySelector(`.mini-card[data-instance-id="${cardId}"]`);
      if (cardEl) cardEl.classList.add('card-playing');
      
      gameSounds.play('play');
      window.gameAPI.playCard(cardId);
    }
  }

  handleLeaveGame() {
    if (confirm(STRINGS.buttons.confirm_end || 'Spiel wirklich verlassen?')) {
      if (window.gameAPI) {
        window.gameAPI.clear();
      }
      window.location.href = '/';
    }
  }

  handleMuteToggle(btn) {
    const isMuted = gameSounds.toggleMute();
    btn.textContent = isMuted ? '🔇' : '🔊';
  }

  _triggerScreenShake() {
    const wrapper = document.querySelector('.page-wrapper');
    if (!wrapper) return;
    wrapper.classList.remove('screen-shake');
    void wrapper.offsetWidth; // Trigger reflow
    wrapper.classList.add('screen-shake');
    setTimeout(() => wrapper.classList.remove('screen-shake'), 500);
  }

  handleDiceRoll() {
    if (window.gameSounds) window.gameSounds.play('click');
    if (window.gameAPI) window.gameAPI.resolveDice();
  }
}

window.gameRenderer = new GameRenderer();
