/* ===================================================
   SOC-PANIC Digital Game – Dynamic UI Renderer
   =================================================== */

class GameRenderer {
  constructor() {
    this.panelStates = {
      'shop-panel': true // default collapsed
    };
    this._currentView = null;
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

    if (state.status === 'LOBBY') {
      this.renderLobby(state);
      this._initListeners(state);
      return;
    }

    // Handle LOADING state (game_state not yet loaded on server)
    if (state.phase === 'LOADING') {
      return; // Wait for next state update with full game data
    }

    if (state.phase === 'GAME_OVER') {
      this.renderEndscreen(state);
      return;
    }

    const role = state.my_player ? state.my_player.role : 'SOC';
    const switched = state.my_player ? state.my_player.switched_to_apt : false;
    const effectiveRole = switched ? 'APT' : role;

    if (effectiveRole === 'SOC') this.renderSOC(state);
    else if (effectiveRole === 'APT') this.renderAPT(state);
    else if (role === 'GM') this.renderGM(state);
    else if (role === 'CYREM') this.renderCYREM(state);
  }

  // ── LOBBY ──────────────────────────────────────

  renderLobby(state) {
    const inner = document.querySelector('.inner--lobby');
    console.log('Renderer: renderLobby called', { innerExists: !!inner, roomCode: state.room_code });
    if (!inner) return;

    const players = state.players || [];
    const myId = state.my_player ? state.my_player.id : null;
    const me = players.find(p => p.id === myId);
    const iAmReady = me ? me.ready : false;

    const playerListHTML = players.map(p => {
      const readyIcon = p.ready ? ' \u2705' : ' \u23F3';
      return `<div class="pill pill--${p.role.toLowerCase()}" style="flex:1 1 45%; margin:2px;">
        <span class="pill-label">${p.role}</span>
        <span class="pill-value">${this._esc(p.name)}${readyIcon}</span>
      </div>`;
    }).join('');

    const lobbyCreate = document.getElementById('lobby-create');
    if (lobbyCreate && state.room_code) {
      const codeEl = lobbyCreate.querySelector('.game-code');
      if (codeEl) codeEl.textContent = state.room_code;
    }

    // Aggressive UI cleanup once in lobby
    const selectorsToHide = [
      '.lobby-btn-group', 
      // '.lobby-logo',  <-- Keep logo visible!
      'h1', 
      'h1', 
      'p[style*="opacity: 0.6"]',
      '#demo-start-btn',
      '.lobby-form',
      '.role-picker',
      '.section-title'
    ];
    
    selectorsToHide.forEach(sel => {
        document.querySelectorAll(sel).forEach(el => {
            // SKIP the logo container and the image inside it
            if (el.id === 'lobby-logo-container' || el.closest('#lobby-logo-container')) {
                return;
            }

            // Only hide header-ish h1/p, not the ones in the lobby display
            if (el.tagName === 'H1' || (el.tagName === 'P' && el.textContent.includes('Card Game'))) {
                 el.style.display = 'none';
            } else if (!el.closest('#lobby-code-display') && !el.closest('#player-list')) {
                 el.style.display = 'none';
            }
        });
    });

    // Force logo visible
    document.querySelectorAll('.lobby-logo').forEach(el => el.style.display = 'block');

    // Ensure the create/join panels themselves are handled correctly
    const createPanel = document.getElementById('lobby-create');
    const joinPanel = document.getElementById('lobby-join');

    if (createPanel) {
        createPanel.style.display = 'block';
        createPanel.style.marginTop = '0';
        // Hide the "Lobby erstellen" button specifically
        const createBtn = createPanel.querySelector('.phase-btn--primary');
        if (createBtn) createBtn.style.display = 'none';
    }
    if (joinPanel) joinPanel.style.display = 'none';

    // Show room code display
    const codeDisplay = document.getElementById('lobby-code-display');
    if (codeDisplay) {
      codeDisplay.classList.remove('hidden');
      codeDisplay.style.cssText = 'display: block !important;';
    }

    // Update player list area
    let playerArea = document.getElementById('player-list');
    if (!playerArea) {
      playerArea = document.createElement('div');
      playerArea.id = 'player-list';
      const footer = inner.querySelector('.game-footer');
      if (footer) inner.insertBefore(playerArea, footer);
      else inner.appendChild(playerArea);
    }
    playerArea.innerHTML = `
      <h2 class="section-title">Spieler (${players.length})</h2>
      <div class="status-header-row" style="flex-wrap:wrap;">${playerListHTML}</div>
      
      <button class="phase-btn ${iAmReady ? 'phase-btn--soc' : 'phase-btn--primary'}"
              style="width:100%;padding:16px;font-size:1.2rem;font-weight:700;margin-top:16px;"
              onclick="window.gameAPI.ready()">
        ${iAmReady ? '\u2705 Bereit! (warte auf andere...)' : '\u25B6 Bereit!'}
      </button>

      <p style="text-align:center;font-size:0.8rem;opacity:0.6;margin-top:10px;">
        Das Spiel startet, wenn alle bereit sind.
      </p>
    `;
  }

  // ── SOC PLAYER VIEW ────────────────────────────

  renderSOC(state) {
    const inner = document.querySelector('.inner');
    if (!inner) return;
    inner.className = 'inner';

    const my = state.my_player;

    // SETUP phase: SOC waits while APT chooses target
    if (state.phase === 'SETUP') {
      inner.innerHTML = `
        ${this.renderStatusHeader(state, 'soc')}
        <div class="setup-waiting">
          <div class="setup-waiting-icon">&#9203;</div>
          <div class="setup-waiting-text">APT w\u00e4hlt ein Ziel\u2026 Bitte warten.</div>
          <div class="setup-waiting-sub">Das Spiel beginnt, sobald das APT-Team ein Ziel gew\u00e4hlt hat.</div>
        </div>
        <h2 class="section-title">Handkarten (${my.hand.length}/7)</h2>
        <div class="hand-disabled">
          <div class="mini-grid">${my.hand.map(c => this.renderMiniCard(c)).join('')}</div>
        </div>
      `;
      return;
    }

    // EVENT phase: show only the event card prominently
    if (state.phase === 'EVENT') {
      inner.innerHTML = `
        ${this.renderStatusHeader(state, 'soc')}
        ${this.renderPhaseBar(state.phase, 'soc', state)}
        ${this._renderEventArea(state)}
        ${this._renderAdvanceButton(state)}
      `;
      window.lastState = state;
      return;
    }

    inner.innerHTML = `
      ${this.renderStatusHeader(state, 'soc')}
      ${this._renderIncomeBreakdown(state, 'soc')}
      ${this._renderFacedownCards(state)}
      ${this.renderShop('SOC', my.points, state.cost_multiplier, state.phase)}
      <h2 class="section-title">Handkarten${my.hand.length > 7 ? ' <span style="color:#ff4444;">— Abwerfen!</span>' : ''}</h2>
      ${this._renderHandWithDiscard(my.hand, my.hand.length > 7)}
      ${this.renderEffectsList(my.active_effects, 'soc', 'Aktive SOC-Effekte')}
      ${this._renderActiveDefenses(state, 'soc')}
      ${state.phase === 'CLEANUP' ? this._renderRoundSummary(state, 'soc') : ''}
      ${this._renderActionButtons(state, 'soc')}
      ${this._renderAdvanceButton(state)}
      <div id="full-cards" style="display:none;">
        ${my.hand.map(c => this.renderFullCard(c)).join('')}
      </div>
    `;

    window.lastState = state;
    this._initOverlayListeners(state.phase, my.points);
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

    // EVENT phase: show only the event card prominently
    if (state.phase === 'EVENT') {
      inner.innerHTML = `
        ${this.renderStatusHeader(state, 'apt')}
        ${this.renderPhaseBar(state.phase, 'apt', state)}
        ${this._renderEventArea(state)}
        ${this._renderAdvanceButton(state)}
      `;
      window.lastState = state;
      return;
    }

    inner.innerHTML = `
      ${this.renderStatusHeader(state, 'apt')}
      ${this._renderIncomeBreakdown(state, 'apt')}
      ${this.renderShop('APT', my.points, state.cost_multiplier, state.phase)}
      <h2 class="section-title">Handkarten${my.hand.length > 7 ? ' <span style="color:#ff4444;">\u2014 Abwerfen!</span>' : ''}</h2>
      ${this._renderHandWithDiscard(my.hand, my.hand.length > 7)}
      ${this.renderEffectsList(my.active_effects, 'apt', 'Aktive APT-Effekte')}
      ${this._renderActiveDefenses(state, 'apt')}
      ${state.phase === 'CLEANUP' ? this._renderRoundSummary(state, 'apt') : ''}
      ${this._renderAdvanceButton(state)}
      <div id="full-cards" style="display:none;">
        ${my.hand.map(c => this.renderFullCard(c)).join('')}
      </div>
    `;

    window.lastState = state;
    this._initOverlayListeners(state.phase, my.points);
  }

  // ── GAMEMASTER VIEW ────────────────────────────

  renderGM(state) {
    const inner = document.querySelector('.inner');
    if (!inner) return;
    inner.className = 'inner inner--wide';

    const socPlayers = state.players.filter(p => p.role === 'SOC');
    const aptPlayers = state.players.filter(p => p.role === 'APT');
    const socPoints = socPlayers.reduce((sum, p) => sum + p.points, 0);
    const aptPoints = aptPlayers.reduce((sum, p) => sum + p.points, 0);
    const socCards = socPlayers.reduce((sum, p) => sum + p.hand_count, 0);
    const aptCards = aptPlayers.reduce((sum, p) => sum + p.hand_count, 0);

    inner.innerHTML = `
      <section class="status-header status-header--gm">
        <h1 class="status-header-title">SOC-PANIC GameMaster</h1>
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
            <span class="pill-value">${state.phase}</span>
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

  // ── CYREM VIEW ─────────────────────────────────

  renderCYREM(state) {
    const inner = document.querySelector('.inner');
    if (!inner) return;
    inner.className = 'inner inner--medium';

    const scenario = state.active_scenario;

    inner.innerHTML = `
      <section class="status-header status-header--cyrem">
        <h1 class="status-header-title">CYREM Coordinator</h1>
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
      <div class="game-footer">${typeof VERSION !== 'undefined' ? (VERSION + ' (Build ' + (typeof BUILD !== 'undefined' ? BUILD : '') + ')') : 'game.soc-panic.de'}</div>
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

    const isAPT = state.winner === 'APT';
    const stats = state.stats || {};

    wrapper.innerHTML = `
      <div class="endscreen endscreen--${isAPT ? 'apt' : 'soc'}">
        <div class="endscreen-icon">${isAPT ? '&#128128;' : '&#128737;'}</div>
        <div class="endscreen-title">${isAPT ? 'MAJOR BREACH' : 'CONTAINMENT'}</div>
        <div class="endscreen-subtitle">${this._winReasonText(state.winner, state.win_reason)}</div>
        <div class="endscreen-stats">
          <h3>Spielstatistiken</h3>
          <div class="stat-row"><span>Runden gespielt</span><span class="stat-value">${state.round_number}</span></div>
          <div class="stat-row"><span>Karten gespielt (SOC)</span><span class="stat-value">${stats.cards_played_soc || 0}</span></div>
          <div class="stat-row"><span>Karten gespielt (APT)</span><span class="stat-value">${stats.cards_played_apt || 0}</span></div>
          <div class="stat-row"><span>SOC-Punkte (Ende)</span><span class="stat-value text-soc">${this._getTeamPoints(state.players, 'SOC')}</span></div>
          <div class="stat-row"><span>APT-Punkte (Ende)</span><span class="stat-value text-apt">${this._getTeamPoints(state.players, 'APT')}</span></div>
          ${state.apt_target ? `<div class="stat-row"><span>Hochste Stage erreicht</span><span class="stat-value">${state.apt_target.current_stage}</span></div>` : ''}
          <div class="stat-row"><span>Konter eingesetzt</span><span class="stat-value">${stats.counters_used || 0}</span></div>
        </div>
        <div class="endscreen-actions">
          <button class="endscreen-btn" onclick="window.gameAPI.clear(); location.href='index.html'">Neues Spiel</button>
          <button class="endscreen-link" onclick="window.gameAPI.clear(); location.href='index.html'">Zuruck zur Lobby</button>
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

    const clickHandler = !isSOC && target ? `onclick="window.gameRenderer._showTargetCard('${target.card_id}')" style="cursor:pointer;"` : '';

    return `
      <section class="status-header status-header--${team}">
        <div class="status-header-target" ${clickHandler}>
          <div class="target-info">
             <img src="icons/apttarget.png" class="target-icon" alt="Target">
             <div class="target-title">${this._esc(targetTitle)}</div>
          </div>
          <div class="target-status">
             <div class="target-status-label">Aktueller Status:</div>
             <div class="target-stage">${this._esc(targetDesc)}</div>
          </div>
        </div>
        <div class="status-header-row">
          <div class="pill pill--${team}"><span class="pill-label">${isSOC ? 'SOC' : 'APT'}-Punkte</span><span class="pill-value">${myPoints}</span></div>
          <div class="pill pill--${team}"><span class="pill-label">Runde</span><span class="pill-value">${state.round_number}</span></div>
          <div class="pill pill--${team} phase"><span class="pill-label">Phase</span><span class="pill-value">${state.phase}</span></div>
          <div class="pill pill--enemy-${isSOC ? 'apt' : 'soc'}"><span class="pill-label">${enemyLabel}</span><span class="pill-value">${enemyPoints}</span></div>
        </div>
        ${this._renderPhaseInfoRow(state.phase, team, state)}
      </section>
    `;
  }

  _renderPhaseInfoRow(phase, team, state) {
    const infos = {
      'BUDGET': { icon: '&#128176;', text: 'Punkte werden automatisch verteilt. Warte auf die n\u00e4chste Phase.' },
      'SHOP':   { icon: '&#128722;', text: 'Shop ge\u00f6ffnet: Karte w\u00e4hlen.' },
      'ACTION': { icon: '&#9889;',   text: 'Aktionsphase.' },
      'CLEANUP':{ icon: '&#128465;', text: 'Aufr\u00e4umen: Max 7 Handkarten.' },
    };

    if (phase === 'ACTION' && state) {
      const sub = (state.stats || {}).sub_phase || 'a';
      const points = state.my_player.points;
      const isSOC = team === 'soc';
      const isAPT = !isSOC;
      
      if (sub === 'a') return isSOC 
        ? `<div class="status-header-info">Verdeckt legen! W\u00e4hle Tools aus deiner Hand.</div>`
        : `<div class="status-header-info status-header-info--waiting">SOC legt verdeckt...</div>`;
      if (sub === 'b') return isAPT
        ? `<div class="status-header-info">Angriff! Spiele deine Karten.</div>`
        : `<div class="status-header-info status-header-info--waiting">APT greift an...</div>`;
      if (sub === 'c') return isSOC
        ? `<div class="status-header-info">Reaktion! Aktiviere Verdeckte oder spiele Handkarten.</div>`
        : `<div class="status-header-info status-header-info--waiting">SOC reagiert...</div>`;
      if (sub === 'd') return `<div class="status-header-info">Aufl\u00f6sung...</div>`;
    }

    const info = infos[phase];
    if (!info) return '';
    return `<div class="status-header-info status-header-info--${team}">${info.text}</div>`;

  }

  renderPhaseBar(phase, team, state) {
    return `
      ${this._renderPhaseInfobox(phase, team, state)}
    `;
  }

  renderMiniCard(card) {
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

    return `
      <button class="mini-card ${cssClass}" 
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

  renderShop(role, points, multiplier, phase) {
    const isSOC = role === 'SOC';
    const isShopPhase = phase === 'SHOP' || phase === 'BUDGET';

    // Only show shop during shopping-eligible phases
    if (!isShopPhase) return '';

    const items = isSOC
      ? [
          { icon: 'defense.png', name: 'Defense', category: 'DEFENSE', cost: 0 },
          { icon: 'tool.png', name: 'Tools', category: 'TOOL', cost: 0 },
        ]
      : [
          { icon: 'apttool.png', name: 'APT Tools', category: 'APT_TOOLS', cost: 0 },
          { icon: 'insider.png', name: 'Insider/Bug', category: 'INSIDER', cost: 0 },
        ];

    return `
      <section class="panel panel--${isSOC ? 'soc' : 'apt'}" id="shop-panel">
        <div class="panel-title">Shop \u2013 Karten kaufen</div>
        <div class="panel-body" style="padding-top:8px;">
          ${ `
            <div class="shop-grid">
              ${items.map(item => {
                const actualCost = Math.round(item.cost * (multiplier || 1));
                const canAfford = points >= actualCost;
                const enabled = isShopPhase && canAfford;
                return `
                <div class="shop-item ${!enabled ? 'shop-item--disabled' : ''}"
                     ${enabled ? `onclick="window.gameAPI.buyCard('${item.category}')" style="cursor:pointer;"` : ''}
                     ${!canAfford && isShopPhase ? `title="Nicht genug Punkte (${points}/${actualCost})"` : ''}>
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
              <h2 class="dice-overlay-title">Ergebnis!</h2>
              <div class="dice-result-display">
                <span class="dice-result-face dice-result-bounce">${face}</span>
                <span class="dice-result-number">${roll}</span>
              </div>
              <div class="dice-result-effect">${this._esc(effect || '')}</div>
              <button class="phase-btn phase-btn--primary" onclick="document.getElementById('card-overlay').classList.remove('active');" style="width:100%;margin-top:16px;padding:14px;">OK</button>
            </div>
          `;
        }
      }, 400);
    } else {
      // Fallback if no cube (direct result without animation)
      const slot = overlay.querySelector('.overlay-card-slot');
      if (slot) {
        slot.innerHTML = `
          <div class="dice-overlay">
            <h2 class="dice-overlay-title">Ergebnis!</h2>
            <div class="dice-result-display">
              <span class="dice-result-face dice-result-bounce">${face}</span>
              <span class="dice-result-number">${roll}</span>
            </div>
            <div class="dice-result-effect">${this._esc(effect || '')}</div>
            <button class="phase-btn phase-btn--primary" onclick="document.getElementById('card-overlay').classList.remove('active');" style="width:100%;margin-top:16px;padding:14px;">OK</button>
          </div>
        `;
      }
      overlay.classList.add('active');
    }
  }

  // ── CARD PLAYED NOTIFICATION ──────────────────

  renderCardPlayedNotification(state, data) {
    // Show notification for everyone to ensure combat/block info is visible
    // const myId = state && state.my_player ? state.my_player.id : null;
    // const myRole = state && state.my_player ? state.my_player.role : null;
    // if (data.player_role === myRole) return;

    const container = document.getElementById('notification-container');
    const card = data.card || {};
    const effects = data.effects || [];
    const isAPT = data.player_role === 'APT';
    const team = isAPT ? 'apt' : 'soc';

    // Build effect summary
    let effectLines = [];
    for (const e of effects) {
      if (e.type === 'soc_damage') effectLines.push(`SOC verliert ${e.amount} Punkte`);
      else if (e.type === 'soc_gain') effectLines.push(`SOC gewinnt ${e.amount} Punkte`);
      else if (e.type === 'point_change') effectLines.push(`${e.target || ''} ${e.amount > 0 ? '+' : ''}${e.amount} Punkte`);
      else if (e.type === 'synergy_bonus') effectLines.push(`Synergie-Bonus: +${e.amount}`);
      else if (e.type === 'cost_multiplier') effectLines.push(`Kostenmodifikator: x${e.factor}`);
      else if (e.type === 'dice_needed') effectLines.push('W\u00fcrfelwurf erforderlich');
      else if (e.type === 'negated') effectLines.push('\u274c Effekt negiert!');
      else if (e.type === 'prevented') effectLines.push('\u26d4 Karte verhindert!');
      else if (e.type === 'negate_next') effectLines.push(`\u26a1 N\u00e4chste ${e.card_type || ''}-Karte wird negiert`);
      else if (e.type === 'damage_reduction') effectLines.push(`\ud83d\udee1\ufe0f Schadensreduktion: ${e.percent ? e.percent + '%' : '-' + e.amount}`);
      else if (e.type === 'damage_immunity') effectLines.push('\ud83d\udee1\ufe0f N\u00e4chster Angriff: kein Punktverlust');
      else if (e.type === 'prevent_card') effectLines.push(`\u26d4 Verhindert n\u00e4chste ${e.card_type || ''}-Karte`);
      else if (e.type === 'reveal') effectLines.push('\ud83d\udd0d Karte aufgedeckt!');
      else if (e.type === 'extra_play') effectLines.push('\u23e9 Extra-Zug!');
      else if (e.type === 'skip_turn') effectLines.push(`\u23f8 ${e.target || 'SOC'} muss aussetzen`);
      else if (e.type === 'discard') effectLines.push(`\ud83d\uddd1\ufe0f ${e.target || ''} wirft ${e.card_type || ''}-Karte ab`);
      else if (e.type === 'draw_card') effectLines.push(`\ud83c\udccf ${e.count || 1} Karte(n) gezogen`);
      else if (e.type === 'peek') effectLines.push(`\ud83d\udc41\ufe0f Oberste ${e.deck || ''}-Karte angesehen`);
      else if (e.type === 'remove_card') effectLines.push(`\u2716 ${e.removed || 0} ${e.card_type || ''}-Karte(n) entfernt`);
      else if (e.type === 'damage_bonus') effectLines.push(`\ud83d\udca5 +${e.amount} Bonusschaden`);
      else if (e.type === 'potential_stage_advance') effectLines.push(`\u2b06\ufe0f Stage ${e.stage} erreichbar`);
    }

    const effectHtml = effectLines.length > 0
      ? `<div class="cpn-effects">${effectLines.join(' &bull; ')}</div>`
      : '';

    const textHtml = (card.text || []).join('<br>');

    // Create notification element
    const notif = document.createElement('div');
    notif.className = `card-played-notif card-played-notif--${team}`;
    notif.innerHTML = `
      <div class="cpn-header">
        <span class="cpn-icon">${isAPT ? '&#128128;' : '&#128737;'}</span>
        <span class="cpn-title">${this._esc(data.player_name)} spielt eine Karte!</span>
      </div>
      <div class="cpn-card">
        <div class="cpn-card-category">${this._esc(card.category || '')}</div>
        <div class="cpn-card-name">${this._esc(card.title || '')}</div>
        ${textHtml ? `<div class="cpn-card-text">${textHtml}</div>` : ''}
      </div>
      ${effectHtml}
      <button class="cpn-dismiss cpn-dismiss--${team}">Gelesen</button>
    `;
    document.body.appendChild(notif);

    // Animate in
    requestAnimationFrame(() => notif.classList.add('active'));

    // Dismiss only on button click
    notif.querySelector('.cpn-dismiss').addEventListener('click', () => {
      notif.classList.remove('active');
      setTimeout(() => notif.remove(), 400);
    });
  }

  // ── PRIVATE HELPERS ────────────────────────────

  _renderRoundSummary(state, team) {
    const log = state.log || [];
    const round = state.round_number;

    // Find current round's log entries:
    // Look backwards for the last "Budget-Phase" marker to find round start
    let roundStartIdx = 0;
    for (let i = log.length - 1; i >= 0; i--) {
      const msg = log[i].message || '';
      if (msg.includes('Budget-Phase')) {
        roundStartIdx = i;
        break;
      }
    }
    const roundLog = log.slice(roundStartIdx);

    // Categorise entries
    const income = [];
    const purchases = [];
    const cardsPlayed = [];
    const counters = [];
    const other = [];

    for (const entry of roundLog) {
      const m = entry.message || '';
      const t = entry.entry_type || '';
      if (m.includes('Einkommen') || m.includes('Budget-Phase')) {
        income.push(entry);
      } else if (m.includes('kauft')) {
        purchases.push(entry);
      } else if (m.includes('spielt') || m.includes('setzt') || m.includes('Synergie') || m.includes('verliert') || m.includes('gewinnt')) {
        cardsPlayed.push(entry);
      } else if (m.includes('kontert') || m.includes('Konter')) {
        counters.push(entry);
      } else if (!m.includes('Phase gestartet') && !m.includes('Phase beginnt')) {
        other.push(entry);
      }
    }

    // Points overview
    const socPoints = this._getTeamPoints(state.players, 'SOC');
    const aptPoints = this._getTeamPoints(state.players, 'APT');
    const targetStage = state.apt_target ? state.apt_target.current_stage : 0;

    const renderSection = (title, icon, entries, cssClass) => {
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

        <div class="rs-scores">
          <div class="rs-score rs-score--soc">
            <span class="rs-score-label">SOC</span>
            <span class="rs-score-value">${socPoints}</span>
          </div>
          <div class="rs-score rs-score--apt">
            <span class="rs-score-label">APT</span>
            <span class="rs-score-value">${aptPoints}</span>
          </div>
          ${state.apt_target ? `
            <div class="rs-score rs-score--stage">
              <span class="rs-score-label">APT Stage</span>
              <span class="rs-score-value">${targetStage}</span>
            </div>
          ` : ''}
        </div>

        ${renderSection('Einkommen', '&#128176;', income)}
        ${renderSection('Eink\u00e4ufe', '&#128722;', purchases)}
        ${renderSection('Gespielte Karten & Effekte', '&#9889;', cardsPlayed)}
        ${renderSection('Konter', '&#128737;', counters)}
        ${renderSection('Sonstiges', '&#128196;', other)}
      </section>
    `;
  }

  _renderHandWithDiscard(hand, needsDiscard) {
    if (!needsDiscard) {
      return `<div class="mini-grid">${hand.map(c => this.renderMiniCard(c)).join('')}</div>`;
    }
    const excess = hand.length - 7;
    return `
      <p style="color:#ff4444;text-align:center;font-weight:700;margin:4px 0;">
        Wahle ${excess} Karte${excess > 1 ? 'n' : ''} zum Abwerfen (antippen):
      </p>
      <div class="mini-grid" id="discard-grid">
        ${hand.map(c => `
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
        Auswahlen zum Abwerfen (0/${excess})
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
      'BUDGET': { icon: '&#128176;', title: 'Einkommen',       text: 'Punkte werden automatisch verteilt. Warte auf die n\u00e4chste Phase.' },
      'SHOP':   { icon: '&#128722;', title: 'Karten kaufen',   text: '\u00d6ffne den Shop unten und tippe auf eine Kategorie, um eine Karte zu kaufen.' },
      'ACTION': { icon: '&#9889;',   title: 'Karte spielen',   text: 'Tippe auf eine Handkarte und w\u00e4hle \u00abKarte spielen\u00bb im Detail-Popup.' },
      'CLEANUP':{ icon: '&#128465;', title: 'Aufr\u00e4umen',  text: 'Wirf \u00fcbersch\u00fcssige Karten ab (max\u00a07 Handkarten).' },
    };

    // Override with sub-phase specific info during ACTION
    if (phase === 'ACTION' && state) {
      const subPhase = (state.stats || {}).sub_phase;
      const isSOC = team === 'soc';
      const subInfos = {
        'a': isSOC
          ? { icon: '&#128737;', title: 'Zug: SOC \u2013 Verdeckt legen', text: 'Lege deine Verteidigungskarten verdeckt ab. Tippe auf eine Handkarte und w\u00e4hle \u00abVerdeckt legen\u00bb.' }
          : { icon: '&#9203;',   title: 'Zug: SOC legt verdeckt', text: 'Das SOC-Team legt Verteidigungskarten verdeckt ab. Warte auf deinen Zug.' },
        'b': isSOC
          ? { icon: '&#9203;',   title: 'Zug: APT greift an',    text: 'Das APT-Team spielt Angriffskarten. Warte auf deinen Gegenzug.' }
          : { icon: '&#128128;', title: 'Zug: APT \u2013 Angriff',  text: 'Spiele deine Angriffskarten! Tippe auf eine Handkarte und w\u00e4hle \u00abKarte spielen\u00bb.' },
        'c': isSOC
          ? { icon: '&#128737;', title: 'Zug: SOC \u2013 Reaktion', text: 'Reagiere auf den Angriff! Aktiviere verdeckte Karten oder spiele Handkarten.' }
          : { icon: '&#9203;',   title: 'Zug: SOC reagiert',     text: 'Das SOC-Team reagiert auf deinen Angriff. Warte auf die Aufl\u00f6sung.' },
        'd': { icon: '&#9889;',  title: 'Aufl\u00f6sung',            text: 'Effekte werden aufgel\u00f6st.' },
      };
      if (subPhase && subInfos[subPhase]) {
        infos['ACTION'] = subInfos[subPhase];
      }
    }

    const info = infos[phase];
    if (!info) return '';
    return `
      <div class="phase-infobox phase-infobox--${team}">
        <span class="phase-infobox-icon">${info.icon}</span>
        <div>
          <div class="phase-infobox-title">${info.title}</div>
          <div class="phase-infobox-text">${info.text}</div>
        </div>
      </div>
    `;
  }

  _renderAdvanceButton(state) {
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
    


    let opponentHint = '';
    if (opponentReady && !iAmReady) {
      opponentHint = `<div class="phase-ready-hint phase-ready-hint--waiting">Gegner wartet auf dich!</div>`;
    } else if (iAmReady && !opponentReady) {
      opponentHint = `<div class="phase-ready-hint">Warte auf Gegner\u2026</div>`;
    }

    const hasPendingDice = (state.pending_actions || []).some(a => a.action_type === 'dice_roll' && !a.resolved);
    
    // Turn restrictions
    let isMyTurn = true;
    if (phase === 'ACTION') {
      const sub = (state.stats || {}).sub_phase || 'a';
      const myRole = state.my_player.switched_to_apt ? 'APT' : state.my_player.role;
      if (sub === 'a' && myRole !== 'SOC') isMyTurn = false;
      if (sub === 'b' && myRole !== 'APT') isMyTurn = false;
      if (sub === 'c' && myRole !== 'SOC') isMyTurn = false;
    }

    const btnDisabled = iAmReady || hasPendingDice || !isMyTurn;
    const btnClass = btnDisabled ? 'phase-btn phase-btn--disabled' : 'phase-btn phase-btn--primary';
    let btnLabel = label;
    if (iAmReady) btnLabel = '\u2705 Bereit \u2013 warte auf Gegner\u2026';
    else if (hasPendingDice) btnLabel = 'Warten auf W\u00fcrfelwurf...';
    else if (!isMyTurn) btnLabel = 'Warte auf Gegner...';
    else if (phase === 'ACTION') {
        // Custom interactive labels
        const sub = (state.stats || {}).sub_phase || 'a';
        const myRole = state.my_player.switched_to_apt ? 'APT' : state.my_player.role;
        if (sub === 'c' && myRole === 'SOC') btnLabel = 'Passen (Keine Reaktion) \u25B6';
        if (sub === 'b' && myRole === 'APT') btnLabel = 'Action Phase beenden \u25B6';
    }
    const btnClick = btnDisabled ? '' : 'onclick="window.gameAPI.advancePhase()"';

    return `
      <div style="margin:16px 0;text-align:center;">
        ${opponentHint}
        <button class="${btnClass}" style="width:100%;padding:16px;font-size:1.1rem;font-weight:700;"
                ${btnClick}>${btnLabel}</button>
        <button style="margin-top:12px;background:none;border:1px solid #ff4444;color:#ff4444;padding:10px 24px;border-radius:8px;cursor:pointer;font-size:0.9rem;"
                onclick="if(confirm('Spiel wirklich beenden?')) window.gameAPI.endGame()">Spiel beenden</button>
      </div>
    `;
  }

  _renderActionButtons() {
    // Pass action during sub_phase "c" is handled by _renderAdvanceButton
    return '';
  }



  _getTeamPoints(players, role) {
    return (players || []).filter(p => p.role === role).reduce((sum, p) => sum + p.points, 0);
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
    
    allMiniCards.forEach((btn, index) => {
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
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
    if (!pa) return '';

    const my = state.my_player;
    const canRoll = pa.data.played_by === String(my.id) || pa.data.played_by === null;

    return `
      <div class="dice-roll-ui" style="text-align:center; padding:10px; border-top: 1px solid #444;">
        <p>Wurf erforderlich!</p>
        ${canRoll
          ? `<button class="phase-btn phase-btn--primary" id="event-roll-btn" onclick="this.disabled=true; this.textContent='Wird gewürfelt...'; window.gameRenderer.showDiceOverlay()">\u{1F3B2} W\u00fcrfeln</button>`
          : `<button class="phase-btn phase-btn--disabled">Gegner w\u00fcrfelt...</button>`
        }
      </div>
    `;
  }

  showDiceOverlay() {
    const overlay = document.getElementById('card-overlay');
    if (!overlay) return;

    // [NEW] Get state to check permissions
    const state = window.lastState || {};
    const my = state.my_player || {};
    
    // Find pending dice action
    const pa = (state.pending_actions || []).find(a => a.action_type === 'dice_roll' && !a.resolved);

    let canRoll = true;
    // If played_by is set, strictly enforce it.
    if (pa && pa.data && pa.data.played_by && String(pa.data.played_by) !== String(my.id)) {
      canRoll = false;
    }

    const slot = overlay.querySelector('.overlay-card-slot');
    if (!slot) return;

    if (canRoll) {
      slot.innerHTML = `
        <div class="dice-overlay">
          <h2 class="dice-overlay-title">\u{1F3B2} W\u00fcrfel werfen!</h2>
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
          <button class="phase-btn phase-btn--primary" style="width:100%;margin-top:16px;padding:16px;font-size:1.2rem;" id="roll-dice-btn">\u{1F3B2} W\u00fcrfeln!</button>
        </div>
      `;
      
      const rollBtn = document.getElementById('roll-dice-btn');
      if (rollBtn) {
        rollBtn.addEventListener('click', () => {
          rollBtn.disabled = true;
          rollBtn.textContent = 'Wird geworfen...';
          const cube = document.getElementById('dice-cube');
          if (cube) cube.classList.add('dice-rolling');
          window.gameAPI.resolveDice();
        });
      }
    } else {
      // Show passive waiting message for non-rollers
      // We use a static cube or a passively rotating one via CSS if available, 
      // but here just a static visual is fine to indicate "waiting".
      slot.innerHTML = `
        <div class="dice-overlay">
          <h2 class="dice-overlay-title">Warten auf Mitspieler...</h2>
           <div class="dice-scene">
             <div class="dice-cube" style="animation: none; transform: rotateX(-20deg) rotateY(-20deg);">
              <div class="dice-face dice-face--1"><span>?</span></div>
              <div class="dice-face dice-face--2"><span>?</span></div>
              <div class="dice-face dice-face--3"><span>?</span></div>
              <div class="dice-face dice-face--4"><span>?</span></div>
              <div class="dice-face dice-face--5"><span>?</span></div>
              <div class="dice-face dice-face--6"><span>?</span></div>
             </div>
           </div>
           <p style="text-align:center; margin-top:16px; opacity:0.7;">
             ${pa && pa.data.played_by ? 'Ein anderer Spieler' : 'Jemand'} muss w\u00fcrfeln.
           </p>
        </div>
      `;
    }
    
    overlay.classList.add('active');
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
        btn.textContent = 'Ausgewählte Karten abwerfen (' + selected.size + '/' + need + ')';
        btn.disabled = selected.size !== need;
        btn.style.opacity = selected.size === need ? '1' : '0.5';
      });
    });

    btn.addEventListener('click', () => {
      if (selected.size === need) {
        window.gameAPI.discard(Array.from(selected));
      }
    });
  }

  _initTimer() {
    let seconds = 180;
    let running = false;
    let interval = null;

    const display = document.querySelector('.timer-display');
    const startBtn = document.querySelector('.timer-btn--start');
    const pauseBtn = document.querySelector('.timer-btn--pause');
    const resetBtn = document.querySelector('.timer-btn--reset');

    function render() {
      if (!display) return;
      const m = Math.floor(seconds / 60);
      const s = seconds % 60;
      display.textContent = String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
      display.classList.toggle('warning', seconds <= 30);
    }

    if (startBtn) startBtn.onclick = () => {
      if (running) return;
      running = true;
      interval = setInterval(() => {
        if (seconds > 0) { seconds--; render(); }
        else { clearInterval(interval); running = false; }
      }, 1000);
    };
    if (pauseBtn) pauseBtn.onclick = () => { clearInterval(interval); running = false; };
    if (resetBtn) resetBtn.onclick = () => { clearInterval(interval); running = false; seconds = 180; render(); };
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
           const isFacedown = btn.closest('.panel--soc') && btn.closest('.panel--soc').querySelector('.panel-title').textContent.includes('Verdeckte');
           
           if (subPhase === 'a' && isSOC) {
                if (isFacedown) {
                    const hint = document.createElement('div');
                    hint.className = 'play-disabled-hint';
                    hint.textContent = 'Diese Karte liegt bereits verdeckt.';
                    slot.appendChild(hint);
                } else {
                    const cat = btn.getAttribute('data-category') || '';
                    if (cat === 'TOOL' || cat === 'DEFENSE') {
                        // VERDECKT LEGEN
                        const fdBtn = document.createElement('button');
                        fdBtn.className = 'phase-btn phase-btn--primary';
                        fdBtn.style.cssText = 'width:100%;margin-top:12px;padding:14px;';
                        fdBtn.textContent = '\ud83d\udc41 Verdeckt legen (Phase 3a)';
                        fdBtn.onclick = () => {
                           window.gameAPI.playCardFacedown(instanceId);
                           overlay.classList.remove('active');
                        };
                        slot.appendChild(fdBtn);
                    } else {
                        const hint = document.createElement('div');
                        hint.className = 'play-disabled-hint';
                        hint.textContent = 'Nur Tool- oder Defense-Karten k\u00f6nnen verdeckt gelegt werden.';
                        slot.appendChild(hint);
                    }
                }
           } else if (subPhase === 'c' && isSOC) {
                if (isFacedown) {
                    const actBtn = document.createElement('button');
                    actBtn.className = 'phase-btn phase-btn--primary';
                    actBtn.style.cssText = 'width:100%;margin-top:12px;padding:14px;';
                    actBtn.textContent = '\u26A1 Aktivieren';
                    actBtn.onclick = () => {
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
                hint.textContent = `Warten auf den Zug (${subPhase === 'b' ? 'APT' : 'SOC'}).`;
                slot.appendChild(hint);
           }
        } else {
          const hint = document.createElement('div');
          hint.className = 'play-disabled-hint';
          hint.textContent = 'Karten spielen erst in der Aktionsphase m\u00f6glich.';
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
      playBtn.textContent = '\u25B6 Karte spielen';
      playBtn.addEventListener('click', (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        window.gameAPI.playCard(instanceId);
        overlay.classList.remove('active');
      });
      slot.appendChild(playBtn);
    }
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
           ${myCards.map(c => this.renderMiniCard(c)).join('')}
        </div>
      </section>
    `;
  }
}

window.gameRenderer = new GameRenderer();
