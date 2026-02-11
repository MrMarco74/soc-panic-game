/* ===================================================
   SOC-PANIC Digital Game – Main Entry Point
   Wires api.js + renderer.js for live gameplay
   =================================================== */

(function () {
  'use strict';

  var api = window.gameAPI;
  var renderer = window.gameRenderer;
  var currentState = null;
  var _renderTimer = null;
  var selectedRole = null;

  // ── Check if API is loaded (static mockup fallback) ──

  if (!api || !renderer) {
    console.log('API/Renderer not loaded – running in static mockup mode');
    initStaticMockup();
    return;
  }

  // ── MESSAGE HANDLER ──────────────────────────────

  api.onMessage = function (msg) {
    switch (msg.type) {
      case 'state_update':
        currentState = msg.data;
        // Debounce rapid state updates to prevent flicker
        if (_renderTimer) cancelAnimationFrame(_renderTimer);
        _renderTimer = requestAnimationFrame(function () {
          renderer.renderState(currentState);
        });
        break;

      case 'counter_window':
        renderer.renderCounterWindow(msg.data.card, msg.data.timeout_ms || 15000);
        break;

      case 'dice_result':
        renderer.renderDiceResult(msg.data.roll, msg.data.effect_text);
        break;

      case 'dice_needed':
        showDicePrompt();
        break;

      case 'game_over':
        if (currentState) {
          currentState.phase = 'GAME_OVER';
          currentState.winner = msg.data.winner;
          currentState.win_reason = msg.data.reason;
          renderer.renderEndscreen(currentState);
        }
        break;

      case 'game_paused':
        showPauseOverlay(true);
        break;

      case 'game_resumed':
        showPauseOverlay(false);
        break;

      case 'player_joined':
        // State update will follow
        break;

      case 'player_left':
        // State update will follow
        break;

      case 'card_played':
        renderer.renderCardPlayedNotification(msg.data, currentState);
        break;

      case 'counter_result':
        if (msg.data.countered) {
          var overlay = document.getElementById('card-overlay');
          if (overlay) overlay.classList.remove('active');
        }
        break;

      case 'error':
        showError(msg.data.message || 'Unbekannter Fehler');
        break;
    }
  };

  // ── INIT ON DOM READY ──────────────────────────

  document.addEventListener('DOMContentLoaded', function () {
    var isLobby = window.location.pathname === '/' ||
                  window.location.pathname.endsWith('index.html');

    // Check for join/host params early to bypass session restore if needed
    var urlParams = new URLSearchParams(window.location.search);
    var joinCodeIdx = urlParams.get('join');
    var hostRoleIdx = urlParams.get('hostRole');

    // Try to restore session ONLY if not joining via link
    if (!joinCodeIdx && api.restore()) {
      api.connect();
      return;
    }

    // If we're on a role-specific page with no session, redirect to lobby
    if (!isLobby) {
      window.location.href = '/';
      return;
    }

    // We're on the lobby page — set up lobby interactions
    initLobbyActions();
  });

  // ── LOBBY ACTIONS ──────────────────────────────

  function initLobbyActions() {
    var createBtn = document.querySelector('[data-lobby="create"]');
    var joinBtn = document.querySelector('[data-lobby="join"]');
    var createPanel = document.getElementById('lobby-create');
    var joinPanel = document.getElementById('lobby-join');

    if (createBtn) {
      createBtn.addEventListener('click', function () {
        createBtn.classList.add('active');
        if (joinBtn) joinBtn.classList.remove('active');
        if (createPanel) createPanel.classList.remove('hidden');
        if (joinPanel) joinPanel.classList.add('hidden');
      });
    }

    if (joinBtn) {
      joinBtn.addEventListener('click', function () {
        joinBtn.classList.add('active');
        if (createBtn) createBtn.classList.remove('active');
        if (joinPanel) joinPanel.classList.remove('hidden');
        if (createPanel) createPanel.classList.add('hidden');
      });
    }

    // Role Picker Logic
    var urlParams = new URLSearchParams(window.location.search);
    var isMarco = urlParams.get('marco') === 'true';
    var joinCodeIdx = urlParams.get('join');
    var hostRoleIdx = urlParams.get('hostRole');

    // Auto-fill Join Code if present
    if (joinCodeIdx) {
      if (joinBtn) joinBtn.classList.add('active');
      if (createBtn) {
        createBtn.classList.remove('active');
        // Disable Create Button
        createBtn.disabled = true;
        createBtn.style.opacity = '0.5';
        createBtn.style.cursor = 'not-allowed';
      }
      
      // Hide Lobby Tabs entirely
      var btnGroup = document.querySelector('.lobby-btn-group');
      if (btnGroup) btnGroup.style.display = 'none';

      // Disable Demo Button
      var demoBtn = document.getElementById('demo-start-btn');
      if (demoBtn) {
        demoBtn.style.display = 'none'; // Hide demo button too
      }

      if (joinPanel) {
        joinPanel.classList.remove('hidden');
        var codeInput = joinPanel.querySelector('.lobby-input');
        if (codeInput) codeInput.value = joinCodeIdx.toUpperCase();
      }
      if (createPanel) createPanel.classList.add('hidden');
    }
    

    var roleGm = document.getElementById('role-gm');
    var roleCyrem = document.getElementById('role-cyrem');

    if (!isMarco) {
      if (roleGm) roleGm.classList.add('locked');
      if (roleCyrem) roleCyrem.classList.add('locked');
    }

    // Role Locking based on Host Role
    if (hostRoleIdx) {
      // Logic: If host is SOC, lock SOC card. If host is APT, lock APT card.
      // Auto-select the OTHER role.
      var targetRole = (hostRoleIdx === 'SOC') ? 'APT' : (hostRoleIdx === 'APT' ? 'SOC' : null);
      
      if (hostRoleIdx === 'SOC') {
        var socCard = document.querySelector('.role-card--soc');
        if (socCard) socCard.classList.add('locked');
      } else if (hostRoleIdx === 'APT') {
        var aptCard = document.querySelector('.role-card--apt');
        if (aptCard) aptCard.classList.add('locked');
      }

      // Auto-select target role
      if (targetRole) {
         selectedRole = targetRole;
         var targetCard = document.querySelector('.role-card--' + targetRole.toLowerCase());
         if (targetCard) targetCard.classList.add('selected');
      }
    }

    document.querySelectorAll('.role-card').forEach(function (card) {
      card.addEventListener('click', function () {
        if (card.classList.contains('locked')) return;
        
        document.querySelectorAll('.role-card').forEach(function (c) { c.classList.remove('selected'); });
        card.classList.add('selected');
        
        var titleEl = card.querySelector('.role-card-title');
        if (titleEl) {
          var roleTitle = titleEl.textContent.trim();
          var roleMap = {
            'SOC Team': 'SOC', 'APT Team': 'APT',
            'GameMaster': 'GM', 'CYREM': 'CYREM',
          };
          selectedRole = roleMap[roleTitle] || roleTitle;
        }
      });
    });

    // Invitation Logic
    initInvitationLogic();

    // Create game button
    var startBtn = createPanel ? createPanel.querySelector('.phase-btn') : null;
    if (startBtn) {
      startBtn.addEventListener('click', async function () {
        var nameInput = document.querySelector('.lobby-input');
        var name = nameInput ? nameInput.value.trim() : '';
        if (!name) { showError('Bitte Namen eingeben'); return; }
        if (!selectedRole) { showError('Bitte Rolle wahlen'); return; }

        try {
          startBtn.disabled = true;
          startBtn.textContent = 'Erstelle...';
          var data = await api.createRoom(name, selectedRole);

          // Show room code container
          var codeDisplay = document.getElementById('lobby-code-display');
          if (codeDisplay) codeDisplay.classList.remove('hidden');

          // Update room code text
          var codeEl = createPanel.querySelector('.game-code');
          if (codeEl) codeEl.textContent = data.room_code;

          // Change button to "Start Game"
          startBtn.textContent = 'Spiel starten';
          startBtn.disabled = false;
          startBtn.onclick = async function () {
            try {
              await api.startGame();
              api.connect();
            } catch (e) {
              showError(e.message);
            }
          };

          // Connect WebSocket to see lobby updates
          api.connect();
        } catch (e) {
          startBtn.disabled = false;
          startBtn.textContent = 'Spiel starten';
          showError(e.message);
        }
      });
    }

    // Join game button
    var joinSubmitBtn = joinPanel ? joinPanel.querySelector('.phase-btn') : null;
    if (joinSubmitBtn) {
      joinSubmitBtn.addEventListener('click', async function () {
        var nameInput = document.querySelector('.lobby-form .lobby-input');
        var codeInput = joinPanel.querySelector('.lobby-input');
        var name = nameInput ? nameInput.value.trim() : '';
        var code = codeInput ? codeInput.value.trim().toUpperCase() : '';
        if (!name) { showError('Bitte Namen eingeben'); return; }
        if (!code) { showError('Bitte Spielcode eingeben'); return; }
        if (!selectedRole) { showError('Bitte Rolle wahlen'); return; }

        try {
          joinSubmitBtn.disabled = true;
          await api.joinRoom(code, name, selectedRole);
          api.connect();
        } catch (e) {
          joinSubmitBtn.disabled = false;
          showError(e.message);
        }
      });
    }
  }

  function initInvitationLogic() {
    var inviteBtn = document.getElementById('lobby-invite-btn');
    var inviteOverlay = document.getElementById('invite-overlay');
    var inviteClose = document.getElementById('invite-close');
    var qrcodeContainer = document.getElementById('lobby-qrcode');
    var inviteLinkInput = document.getElementById('lobby-invite-link');

    if (inviteBtn && inviteOverlay) {
      inviteBtn.addEventListener('click', function() {
        // Use dynamic room code from API or fallback to text content
        var roomCode = window.gameAPI ? window.gameAPI.roomCode : null;
        if (!roomCode) {
           var codeEl = document.querySelector('.game-code');
           roomCode = codeEl ? codeEl.textContent.trim() : 'UNKNOWN';
        }
        
        // Append hostRole if available (from outer scope variable selectedRole)
        var roleParam = selectedRole ? '&hostRole=' + selectedRole : '';
        var inviteUrl = window.location.origin + window.location.pathname + '?join=' + roomCode + roleParam;
        inviteLinkInput.value = inviteUrl;


        // Generate QR if not already done
        if (qrcodeContainer && qrcodeContainer.innerHTML === '') {
          new QRCode(qrcodeContainer, {
            text: inviteUrl,
            width: 200,
            height: 200,
            colorDark : "#000000",
            colorLight : "#ffffff",
            correctLevel : QRCode.CorrectLevel.H
          });
        }

        inviteOverlay.classList.add('active');
        inviteOverlay.setAttribute('aria-hidden', 'false');
      });
    }

    if (inviteClose) {
      inviteClose.addEventListener('click', function() {
        inviteOverlay.classList.remove('active');
        inviteOverlay.setAttribute('aria-hidden', 'true');
      });
    }

    // Copy to clipboard
    var copyBtn = document.getElementById('lobby-copy-btn');
    if (copyBtn) {
      copyBtn.addEventListener('click', function() {
        inviteLinkInput.select();
        document.execCommand('copy');
        copyBtn.textContent = '✅';
        setTimeout(function() { copyBtn.textContent = '📋'; }, 2000);
      });
    }

    // WhatsApp
    var waBtn = document.getElementById('lobby-wa-btn');
    if (waBtn) {
      waBtn.addEventListener('click', function() {
        var text = encodeURIComponent("Tritt meiner SOC-PANIC Session bei! Hier ist dein Login-Link: " + inviteLinkInput.value);
        window.open('https://wa.me/?text=' + text, '_blank');
      });
    }

    // Native Share
    var shareBtn = document.getElementById('lobby-share-btn');
    if (shareBtn) {
      shareBtn.addEventListener('click', async function() {
        if (navigator.share) {
          try {
            await navigator.share({
              title: 'SOC-PANIC Einladung',
              text: 'Tritt meiner SOC-PANIC Session bei!',
              url: inviteLinkInput.value,
            });
          } catch (err) { console.error("Share failed:", err); }
        } else {
          alert("Sharing wird von deinem Browser nicht direkt unterstützt. Nutze den Kopieren-Button.");
        }
      });
    }
  }

  // ── DICE PROMPT ────────────────────────────────

  function showDicePrompt() {
    var overlay = document.getElementById('card-overlay');
    if (!overlay) return;
    var slot = overlay.querySelector('.overlay-card-slot');
    if (slot) {
      slot.innerHTML = '<div class="counter-prompt">' +
        '<h2>Wurfel werfen!</h2>' +
        '<div class="dice-result" style="font-size:4rem;text-align:center;margin:16px 0;">?</div>' +
        '<button class="phase-btn phase-btn--primary" style="width:100%;" id="roll-dice-btn">Wurfel</button>' +
        '</div>';
    }
    overlay.classList.add('active');

    var rollBtn = document.getElementById('roll-dice-btn');
    var resultEl = slot ? slot.querySelector('.dice-result') : null;
    if (rollBtn) {
      rollBtn.addEventListener('click', function () {
        rollBtn.disabled = true;
        rollBtn.textContent = '...';
        // Animate random numbers while waiting for server result
        var interval = setInterval(function () {
          var val = Math.floor(Math.random() * 6) + 1;
          if (resultEl) resultEl.textContent = val;
        }, 80);
        // Send roll to server — the dice_result event will show the real value
        api.rollDice();
        // Stop animation after a short delay; server result arrives via dice_result event
        setTimeout(function () { clearInterval(interval); }, 1000);
        rollBtn.textContent = 'Geworfen!';
      });
    }
  }

  // ── COUNTER CARD SELECTION ─────────────────────

  window._selectCounterCard = function () {
    if (!currentState || !currentState.my_player) return;
    var hand = currentState.my_player.hand || [];
    var overlay = document.getElementById('card-overlay');
    if (!overlay) return;
    var slot = overlay.querySelector('.overlay-card-slot');
    if (!slot) return;

    function esc(s) { var d = document.createElement('div'); d.textContent = s; return d.innerHTML; }

    slot.innerHTML = '<div class="counter-prompt"><h2>Konter-Karte wahlen</h2>' +
      '<div class="mini-grid">' +
      hand.map(function (c) {
        var safeId = esc(c.instance_id || '');
        var safeTitle = esc(c.title || '');
        return '<button class="mini-card counter-card-option" data-counter-id="' + safeId + '">' +
          '<div class="mini-card-title">' + safeTitle + '</div></button>';
      }).join('') +
      '</div></div>';

    // Bind click handlers safely (no inline onclick)
    slot.querySelectorAll('.counter-card-option').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var cardId = btn.getAttribute('data-counter-id');
        window.gameAPI.counter(cardId);
        overlay.classList.remove('active');
        overlay.setAttribute('aria-hidden', 'true');
      });
    });
  };

  // ── PAUSE OVERLAY ──────────────────────────────

  function showPauseOverlay(show) {
    var existing = document.getElementById('pause-overlay');
    if (show) {
      if (!existing) {
        var div = document.createElement('div');
        div.id = 'pause-overlay';
        div.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,0.8);display:flex;align-items:center;justify-content:center;z-index:9999;';
        div.innerHTML = '<div style="text-align:center;color:#f28c28;font-size:2rem;font-weight:900;">&#9208; PAUSIERT</div>';
        document.body.appendChild(div);
      }
    } else {
      if (existing) existing.remove();
    }
  }

  // ── ERROR DISPLAY ──────────────────────────────

  function showError(msg) {
    var existing = document.querySelector('.error-toast');
    if (existing) existing.remove();

    var toast = document.createElement('div');
    toast.className = 'error-toast';
    toast.style.cssText = 'position:fixed;bottom:20px;left:50%;transform:translateX(-50%);background:#ff4444;color:#fff;padding:12px 24px;border-radius:8px;z-index:10000;font-weight:700;max-width:80%;text-align:center;';
    toast.textContent = msg;
    document.body.appendChild(toast);
    setTimeout(function () { toast.remove(); }, 4000);
  }

  // ── STATIC MOCKUP FALLBACK ─────────────────────

  function initStaticMockup() {
    document.addEventListener('DOMContentLoaded', function () {
      initOverlay();
      initPanelToggles();
      initPhaseSwitching();
      initDiceRoller();
      initTimer();
      initRuleSections();
      initCardBrowserTabs();
      initLobbyStatic();
      initRoleLocking();
      initInvitationLogic();
      initEndscreenToggle();
      initScenarioSelector();
    });
  }

  /* ── Static mockup functions (fallback for non-API pages) ── */

  function initOverlay() {
    var overlay = document.getElementById('card-overlay');
    if (!overlay) return;
    var slot = overlay.querySelector('.overlay-card-slot');
    var closeBtn = overlay.querySelector('.overlay-close');
    var fullCards = document.getElementById('full-cards');

    document.querySelectorAll('.mini-card[data-card-id]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        if (!fullCards) return;
        var original = fullCards.querySelector('#' + btn.getAttribute('data-card-id'));
        if (!original) return;
        slot.innerHTML = '';
        slot.appendChild(original.cloneNode(true));
        overlay.classList.add('active');
        overlay.setAttribute('aria-hidden', 'false');
      });
    });

    if (closeBtn) closeBtn.addEventListener('click', function () {
      overlay.classList.remove('active');
      overlay.setAttribute('aria-hidden', 'true');
      slot.innerHTML = '';
    });

    overlay.addEventListener('click', function (e) {
      if (e.target === overlay) {
        overlay.classList.remove('active');
        overlay.setAttribute('aria-hidden', 'true');
      }
    });

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && overlay.classList.contains('active')) {
        overlay.classList.remove('active');
        overlay.setAttribute('aria-hidden', 'true');
      }
    });
  }

  function initPanelToggles() {
    document.querySelectorAll('.panel-collapsible .panel-toggle').forEach(function (toggle) {
      toggle.addEventListener('click', function () {
        toggle.closest('.panel-collapsible').classList.toggle('collapsed');
      });
    });
  }

  var phases = ['Budget', 'Shop', 'Action', 'Cleanup'];
  function initPhaseSwitching() {
    document.querySelectorAll('.phase-control-btn').forEach(function (btn) {
      btn.addEventListener('click', function () {
        document.querySelectorAll('.phase-control-btn').forEach(function (b) { b.classList.remove('active'); });
        btn.classList.add('active');
        var phasePills = document.querySelectorAll('.pill.phase .pill-value');
        phasePills.forEach(function (p) { p.textContent = btn.textContent.trim(); });
      });
    });

    var nextBtn = document.querySelector('.phase-next-btn');
    if (nextBtn) {
      nextBtn.addEventListener('click', function () {
        var current = document.querySelector('.phase-control-btn.active');
        if (!current) return;
        var idx = Array.from(document.querySelectorAll('.phase-control-btn')).indexOf(current);
        var nextIdx = (idx + 1) % phases.length;
        var buttons = document.querySelectorAll('.phase-control-btn');
        if (buttons[nextIdx]) buttons[nextIdx].click();
      });
    }
  }

  function initDiceRoller() {
    document.querySelectorAll('.dice-roll-btn').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var display = btn.closest('.panel, .card-dice-flex, .dice-container')
          ? btn.closest('.panel, .card-dice-flex, .dice-container').querySelector('.dice-result') : null;
        btn.disabled = true;
        btn.textContent = '...';
        var rolls = 0;
        var interval = setInterval(function () {
          var val = Math.floor(Math.random() * 6) + 1;
          if (display) display.textContent = val;
          btn.textContent = val;
          rolls++;
          if (rolls >= 10) {
            clearInterval(interval);
            var final = Math.floor(Math.random() * 6) + 1;
            if (display) display.textContent = final;
            btn.textContent = 'Ergebnis: ' + final;
            btn.disabled = false;
            setTimeout(function () { btn.textContent = 'Wurfel'; }, 3000);
          }
        }, 80);
      });
    });
  }

  var timerState = { seconds: 180, running: false, interval: null };
  function initTimer() {
    var display = document.querySelector('.timer-display');
    if (!display) return;
    function renderTimer() {
      var m = Math.floor(timerState.seconds / 60);
      var s = timerState.seconds % 60;
      display.textContent = String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
      display.classList.toggle('warning', timerState.seconds <= 30);
    }
    var startBtn = document.querySelector('.timer-btn--start');
    var pauseBtn = document.querySelector('.timer-btn--pause');
    var resetBtn = document.querySelector('.timer-btn--reset');
    if (startBtn) startBtn.addEventListener('click', function () {
      if (timerState.running) return;
      timerState.running = true;
      timerState.interval = setInterval(function () {
        if (timerState.seconds > 0) { timerState.seconds--; renderTimer(); }
        else { clearInterval(timerState.interval); timerState.running = false; }
      }, 1000);
    });
    if (pauseBtn) pauseBtn.addEventListener('click', function () { clearInterval(timerState.interval); timerState.running = false; });
    if (resetBtn) resetBtn.addEventListener('click', function () { clearInterval(timerState.interval); timerState.running = false; timerState.seconds = 180; renderTimer(); });
    renderTimer();
  }

  function initRuleSections() {
    document.querySelectorAll('.rule-section-title').forEach(function (title) {
      title.addEventListener('click', function () { title.closest('.rule-section').classList.toggle('open'); });
    });
  }

  function initCardBrowserTabs() {
    document.querySelectorAll('.card-browser-tab').forEach(function (tab) {
      tab.addEventListener('click', function () {
        document.querySelectorAll('.card-browser-tab').forEach(function (t) { t.classList.remove('active'); });
        tab.classList.add('active');
      });
    });
  }

  function initLobbyStatic() {
    var createBtn = document.querySelector('[data-lobby="create"]');
    var joinBtn = document.querySelector('[data-lobby="join"]');
    var createPanel = document.getElementById('lobby-create');
    var joinPanel = document.getElementById('lobby-join');
    if (!createBtn || !joinBtn) return;
    createBtn.addEventListener('click', function () {
      createBtn.classList.add('active'); joinBtn.classList.remove('active');
      if (createPanel) createPanel.classList.remove('hidden');
      if (joinPanel) joinPanel.classList.add('hidden');
    });
    joinBtn.addEventListener('click', function () {
      joinBtn.classList.add('active'); createBtn.classList.remove('active');
      if (joinPanel) joinPanel.classList.remove('hidden');
      if (createPanel) createPanel.classList.add('hidden');
    });

    // Handle "Spiel starten" in static mode
    var startBtn = createPanel ? createPanel.querySelector('.phase-btn') : null;
    if (startBtn) {
      startBtn.addEventListener('click', function() {
        var codeDisplay = document.getElementById('lobby-code-display');
        if (codeDisplay) codeDisplay.classList.remove('hidden');
        startBtn.textContent = 'Spiel gestartet';
        startBtn.disabled = true;
      });
    }
  }


  function initEndscreenToggle() {
    document.querySelectorAll('.preview-toggle').forEach(function (btn) {
      btn.addEventListener('click', function () {
        document.querySelectorAll('.preview-toggle').forEach(function (b) { b.classList.remove('active'); });
        btn.classList.add('active');
        var target = btn.getAttribute('data-show');
        document.querySelectorAll('.page-wrapper').forEach(function (pw) { pw.classList.add('hidden'); });
        var el = document.getElementById(target);
        if (el) el.classList.remove('hidden');
      });
    });
  }

  function initScenarioSelector() {
    document.querySelectorAll('.scenario-card').forEach(function (card) {
      card.addEventListener('click', function () {
        document.querySelectorAll('.scenario-card').forEach(function (c) { c.classList.remove('selected'); });
        card.classList.add('selected');
      });
    });
  }

})();
