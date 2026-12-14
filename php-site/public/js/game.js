/* ===================================================
   SOC-PANIC Digital Game – Main Entry Point
   Wires api.js + renderer_v4.js for live gameplay
   =================================================== */

/**
 * Der ausgelieferte Stand, abgeleitet aus dem Cache-Parameter, mit dem
 * index.html ihre Skripte laedt (…/game.js?v=20260910-10). Der wird bei jedem
 * Deploy hochgezaehlt und ist damit die einzige Angabe, die den tatsaechlich
 * im Browser liegenden Stand beschreibt. Er loeste die von Hand gepflegten
 * Konstanten VERSION/BUILD ab, die zuletzt auf Februar 2025 standen und
 * seit vielen Deploys falsch waren. Bei Rueckfragen zaehlt genau dieser Wert:
 * er zeigt auch, ob jemand eine alte Fassung im Cache haelt.
 */
function deployStand() {
  try {
    var skript = document.querySelector('script[src*="game.js"]');
    var treffer = skript && skript.getAttribute('src').match(/[?&]v=(\d{8})-(\d+)/);
    if (!treffer) return null;
    var d = treffer[1];
    return 'Stand ' + d.slice(0, 4) + '-' + d.slice(4, 6) + '-' + d.slice(6, 8) + ' (' + treffer[2] + ')';
  } catch (e) {
    return null;
  }
}
window.deployStand = deployStand;

/** Traegt den Stand in die Fusszeile der Startseite ein, sobald sie da ist. */
function zeigeVersionInFusszeile() {
  var el = document.getElementById('app-version');
  if (!el) return;
  var stand = deployStand();
  el.textContent = stand ? 'SOC-PANIC \u00b7 ' + stand : 'SOC-PANIC';
}
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', zeigeVersionInFusszeile);
} else {
  zeigeVersionInFusszeile();
}
console.log("SOC-PANIC Digital Game Client - " + (deployStand() || "Stand unbekannt"));

(function () {
  'use strict';

  var api = window.gameAPI;
  var renderer = window.gameRenderer;
  window.rollingDice = false;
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
        if (window.gameSounds) window.gameSounds.play('counter');
        renderer.renderCounterWindow(msg.data.card, msg.data.timeout_ms || 15000);
        break;

      case 'dice_result':
        // Reset rolling flag
        window.rollingDice = false;
        
        // Optimistically mark action as resolved in local state to prevent flicker
        if (currentState && currentState.pending_actions) {
            currentState.pending_actions.forEach(function(a) {
                if (a.action_type === 'dice_roll') a.resolved = true;
            });
        }
        
        renderer.renderDiceResult(msg.data.roll, msg.data.effect_text);
        break;

      case 'dice_needed':
        // Only show the roll overlay to the designated player
        var dicePlayerId = msg.data && msg.data.dice_player_id;
        var myId = currentState && currentState.my_player && currentState.my_player.id;
        if (!dicePlayerId || String(dicePlayerId) === String(myId)) {
          showDicePrompt();
        }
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
        renderer.renderCardPlayedNotification(currentState, msg.data);
        break;

      case 'counter_result':
        if (msg.data.countered) {
          if (window.gameSounds) window.gameSounds.play('blocked');
          var overlay = document.getElementById('card-overlay');
          if (overlay) overlay.classList.remove('active');
        }
        break;

      case 'card_drawn':
        renderer.renderCardDrawnNotification(msg.data.card);
        break;

      case 'error':
        showError(msg.data.error || msg.data.message || 'Unbekannter Fehler');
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
    initFullscreenLogic();

    // Einladungslink: Code vorbefuellen und direkt den Join-Bereich zeigen
    if (joinCodeIdx) {
      applyInviteLink(joinCodeIdx, hostRoleIdx);
    }
  });

  // ── ONBOARDING LOGIC ────────────────────────────

  function updateOnboarding(step) {
    console.log("Updating onboarding to step:", step);
    
    // Update Step Indicator
    document.querySelectorAll('.step-dot').forEach(function(dot) {
      var dotStep = parseInt(dot.getAttribute('data-step'));
      dot.classList.remove('active', 'completed');
      if (dotStep === step) dot.classList.add('active');
      if (dotStep < step) dot.classList.add('completed');
    });

    // Update Sections
    document.querySelectorAll('.lobby-section').forEach(function(sec) {
      var secStep = parseInt(sec.id.replace('section-step-', ''));
      
      sec.classList.remove('active-focus');
      
      // Disable future steps, keep current and past enabled
      if (secStep > step) {
        sec.classList.add('disabled');
      } else {
        sec.classList.remove('disabled');
      }
    });

    var activeSec = document.getElementById('section-step-' + step);
    if (activeSec) {
      activeSec.classList.add('active-focus');
    }

    // Special case: Step 1 hint update
    var nameHint = document.getElementById('name-hint');
    if (nameHint && step > 1) {
      nameHint.textContent = "Identität bestätigt.";
      nameHint.style.color = "#39ff14";
    }
  }

  // ── LOBBY ACTIONS ──────────────────────────────

  function initLobbyActions() {
    console.log("Initializing Bulletproof Lobby Wizard...");
    
    // Audio Init
    if (window.gameSounds) {
      window.gameSounds.play('lobby_sound');
      const resumeAudio = () => {
        window.gameSounds.play('lobby_sound');
        document.removeEventListener('click', resumeAudio);
      };
      document.addEventListener('click', resumeAudio);
    }

    const nameInput = document.getElementById('player-name');
    const roleOptions = document.querySelectorAll('.role-option');
    const difficultyOptions = document.querySelectorAll('.difficulty-option');
    const guidance = document.getElementById('lobby-guidance');
    const createPanel = document.getElementById('lobby-create');
    const joinPanel = document.getElementById('lobby-join');

    // NOTE: bewusst KEIN lokales `selectedRole` — es wuerde die Modul-Variable
    // verdecken, aus der initInvitationLogic den hostRole-Parameter baut.
    selectedRole = null;
    let selectedDifficulty = 'standard';

    const scrollToStep = (stepId) => {
        console.log("Advancing to step:", stepId);
        const el = document.getElementById(stepId);
        if (!el) {
            console.error("Step element not found:", stepId);
            return;
        }
        el.classList.add('is-visible');
        el.classList.remove('lobby-step--disabled');
        el.classList.add('lobby-step--active');

        // Waehrend das Layout unter dem Finger wegscrollt, darf kein Tap
        // durchgehen — sonst trifft man eine andere Kachel als beabsichtigt.
        // Der Wizard wird fuer die Dauer der Animation stillgelegt.
        const wizard = document.getElementById('lobby-wizard');
        if (wizard) {
            wizard.classList.add('lobby-wizard--scrolling');
        }
        setTimeout(() => {
            el.scrollIntoView({ behavior: 'smooth', block: 'start' });
            setTimeout(() => {
                if (wizard) wizard.classList.remove('lobby-wizard--scrolling');
            }, 600);
        }, 100);
    };

    const markStepComplete = (stepNum) => {
        const check = document.getElementById('check-' + stepNum);
        if (check) check.style.display = 'block';
        const step = document.getElementById('step-' + stepNum);
        if (step) {
            step.classList.remove('lobby-step--active');
            step.style.opacity = '0.7';
        }
    };

    const resetFromStep = (stepNum) => {
        for (let i = stepNum; i <= 4; i++) {
            const step = document.getElementById('step-' + i);
            if (step) {
                if (i > stepNum) step.style.display = 'none';
                step.classList.add('lobby-step--disabled');
                step.classList.remove('lobby-step--active');
                step.style.opacity = null;
            }
            const check = document.getElementById('check-' + i);
            if (check) check.style.display = 'none';
        }
    };

    const updateGuidance = (text) => {
        if (guidance) {
            guidance.textContent = text;
            guidance.style.animation = 'none';
            guidance.offsetHeight; 
            guidance.style.animation = 'pulse-guidance 2s infinite ease-in-out';
        }
    };

    // PANEL SWITCHING
    const btnShowJoin = document.getElementById('btn-show-join');
    const btnBackToCreate = document.getElementById('btn-back-to-create');

    if (btnShowJoin) {
        btnShowJoin.addEventListener('click', (ev) => {
            // href="#" wuerde die Seite an den Anfang springen lassen; im
            // Scroll-Container der Lobby sieht das aus, als passiere nichts.
            ev.preventDefault();
            createPanel.classList.add('hidden');
            joinPanel.classList.remove('hidden');
            // Der Container scrollt selbst (.inner--lobby), nach dem Wechsel
            // sonst weiterhin auf der alten Position stehen.
            const scroller = document.querySelector('.inner--lobby');
            if (scroller) scroller.scrollTop = 0;
            window.scrollTo(0, 0);
            const codeInput = document.getElementById('join-code-input');
            if (codeInput) codeInput.focus();
            if (window.gameSounds) window.gameSounds.play('click');
        });
    }

    const btnReload = document.getElementById('btn-reload');
    if (btnReload) {
        btnReload.addEventListener('click', () => {
            window.location.reload();
        });
    }

    if (btnBackToCreate) {
        btnBackToCreate.addEventListener('click', () => {
            joinPanel.classList.add('hidden');
            createPanel.classList.remove('hidden');
            if (window.gameSounds) window.gameSounds.play('click');
        });
    }

    // STEP 1: Name Input
    if (nameInput) {
        const okBtn = document.getElementById('btn-name-ok');
        
        const confirmName = () => {
            const name = nameInput.value.trim();
            if (name.length >= 2) {
                markStepComplete(1);
                scrollToStep('step-2');
                updateGuidance("Willkommen, " + name + "! Wähle jetzt deine Seite.");
                if (window.gameSounds) window.gameSounds.play('ready');
                // Lock name input
                nameInput.disabled = true;
                okBtn.style.display = 'none';
            } else {
                alert("Bitte gib einen Namen mit mindestens 2 Zeichen ein.");
            }
        };

        if (okBtn) {
            okBtn.addEventListener('click', confirmName);
        }
        
        nameInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
                confirmName();
            }
        });

        // Set focus initially
        setTimeout(() => nameInput.focus(), 500);
    }

    // STEP 2: Role Picker
    roleOptions.forEach(opt => {
        opt.addEventListener('click', () => {
            roleOptions.forEach(o => o.classList.remove('selected'));
            opt.classList.add('selected');
            selectedRole = opt.dataset.role;
            if (window.gameSounds) window.gameSounds.play('click');

            markStepComplete(2);
            scrollToStep('step-3');
            updateGuidance("Hervorragend. Wie möchtest du die Mission starten?");
            // Bewusst KEINE Sperre: die Rolle wird erst beim Start ausgelesen,
            // und ein Fehltipp (auf dem Handy leicht, weil scrollToStep das
            // Layout verschiebt) liess sich sonst nur per Reload korrigieren.
        });
    });

    const showWaitingRoom = (code) => {
        // Hide Wizard
        if (createPanel) createPanel.classList.add('hidden');
        if (joinPanel) joinPanel.classList.add('hidden');

        // Show waiting room immediately (renderLobby would otherwise only fill
        // it in on the next poll, leaving the page blank in between).
        const waiting = document.getElementById('lobby-waiting');
        if (waiting) {
            waiting.classList.remove('hidden');
            waiting.style.display = 'block';
        }
        const codeVal = document.getElementById('val-lobby-code');
        if (codeVal && code) codeVal.textContent = code;

        window.scrollTo({ top: 0, behavior: 'smooth' });
    };

    // STEP 3: Opponent Selection
    const btnOpenLobby = document.getElementById('btn-open-lobby');
    const btnChooseBot = document.getElementById('btn-choose-bot');

    if (btnOpenLobby) {
        btnOpenLobby.addEventListener('click', async () => {
            const name = nameInput.value.trim();
            if (!name || !selectedRole) return;
            
            updateGuidance("Erstelle Lobby... Bitte warten.");
            try {
                const roomData = await api.createRoom(name, selectedRole, null);
                showWaitingRoom(roomData.room_code);
                api.connect();
            } catch (err) {
                alert("Fehler: " + err.message);
                updateGuidance("Da lief was schief. Bitte nochmal versuchen.");
            }
        });
    }

    if (btnChooseBot) {
        btnChooseBot.addEventListener('click', () => {
            markStepComplete(3);
            
            // Hide previous steps to make it feel like a "new page"
            document.getElementById('step-1').style.display = 'none';
            document.getElementById('step-2').style.display = 'none';
            document.getElementById('step-3').style.display = 'none';
            
            scrollToStep('step-4');
            updateGuidance("Gute Wahl. Wie stark soll der BOT sein?");
            if (window.gameSounds) window.gameSounds.play('click');
        });
    }

    // STEP 4: Bot Difficulty & Start
    difficultyOptions.forEach(opt => {
        opt.addEventListener('click', () => {
            difficultyOptions.forEach(o => o.classList.remove('selected'));
            opt.classList.add('selected');
            selectedDifficulty = opt.dataset.difficulty;
            if (window.gameSounds) window.gameSounds.play('click');
        });
    });

    const btnStartBot = document.getElementById('btn-start-bot');
    if (btnStartBot) {
        btnStartBot.addEventListener('click', async () => {
            const name = nameInput.value.trim();
            if (!name || !selectedRole) return;

            updateGuidance("Bot wird initialisiert... Mission startet!");
            try {
                await api.createRoom(name, selectedRole, selectedDifficulty);
                // Hide Wizard completely
                if (createPanel) createPanel.classList.add('hidden');
                
                api.connect();
                // For BOT games, we trigger ready immediately to start the action
                setTimeout(() => {
                    api.ready();
                }, 500); 
            } catch (err) {
                alert("Fehler: " + err.message);
                updateGuidance("Bot-Fehler. Bitte nochmal versuchen.");
            }
        });
    }

    // JOIN LOGIC
    const btnJoinSubmit = document.getElementById('btn-join-submit');
    const joinCodeInput = document.getElementById('join-code-input');

    if (btnJoinSubmit && joinCodeInput) {
        btnJoinSubmit.addEventListener('click', async () => {
            const name = nameInput.value.trim() || "Gast";
            const code = joinCodeInput.value.trim().toUpperCase();
            if (code.length === 6) {
                if (!selectedRole) {
                    alert("Bitte w\u00e4hle zuerst deine Seite (SOC, APT oder Zuschauer).");
                    return;
                }
                try {
                    await api.joinRoom(code, name, selectedRole);
                    api.connect();
                } catch (err) {
                    alert("Beitreten fehlgeschlagen: " + err.message);
                }
            } else {
                alert("Bitte gib einen 6-stelligen Code ein.");
            }
        });
    }

    const btnLobbyStart = document.getElementById('btn-lobby-start-game');
    if (btnLobbyStart) {
        btnLobbyStart.addEventListener('click', () => {
            if (window.gameSounds) window.gameSounds.play('click');
            console.log("Lobby: Triggering Ready/Start...");
            api.ready();
            btnLobbyStart.disabled = true;
            btnLobbyStart.textContent = "Warte auf andere...";
        });
    }

    initInvitationLogic();
  }

  /** Bereitet die Lobby fuer einen per Einladungslink eintreffenden Gast vor. */
  function applyInviteLink(joinCode, hostRole) {
    var code = String(joinCode).trim().toUpperCase();
    var codeInput = document.getElementById('join-code-input');
    if (codeInput) codeInput.value = code;

    // Der Gast spielt die Gegenseite des Gastgebers — vorauswaehlen, aber aenderbar lassen.
    var opposite = hostRole === 'SOC' ? 'APT' : (hostRole === 'APT' ? 'SOC' : null);
    if (opposite) {
      var opt = document.querySelector('.role-option[data-role="' + opposite + '"]');
      if (opt) opt.click();
    }

    var showJoin = document.getElementById('btn-show-join');
    if (showJoin) showJoin.click();

    var guidance = document.getElementById('lobby-guidance');
    if (guidance) {
      guidance.textContent = 'Einladung erkannt (' + code + '). Name eingeben, Seite waehlen, beitreten.';
    }
  }

  function initFullscreenLogic() {
    var fsBtn = document.getElementById('fullscreen-toggle');
    if (!fsBtn) return;
    
    // Auto-hide if already in standalone mode (Added to Home Screen)
    var isStandalone = window.navigator.standalone || window.matchMedia('(display-mode: standalone)').matches;
    if (isStandalone) {
      fsBtn.style.display = 'none';
      return;
    }
    
    fsBtn.addEventListener('click', function() {
      var isIOS = /iPad|iPhone|iPod/.test(navigator.userAgent) && !window.MSStream;
      
      if (isIOS) {
        alert("Tipp: Für echtes Fullscreen auf dem iPhone, tippe unten auf das 'Teilen'-Icon (Quadrat mit Pfeil) und wähle 'Zum Home-Bildschirm hinzufügen'. Dann startet das Spiel wie eine App! 📱✨");
      } else {
        if (!document.fullscreenElement) {
          document.documentElement.requestFullscreen().catch(function(e) {
            console.error("Fullscreen error:", e);
          });
          fsBtn.innerText = "✖";
        } else {
          if (document.exitFullscreen) {
            document.exitFullscreen();
          }
          fsBtn.innerText = "⛶";
        }
      }
    });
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
      copyBtn.addEventListener('click', async function() {
        var ok = false;
        try {
          if (navigator.clipboard && navigator.clipboard.writeText) {
            await navigator.clipboard.writeText(inviteLinkInput.value);
            ok = true;
          }
        } catch (e) { ok = false; }
        if (!ok) {
          // Fallback fuer aeltere/unsichere Kontexte
          try {
            inviteLinkInput.removeAttribute('readonly');
            inviteLinkInput.select();
            inviteLinkInput.setSelectionRange(0, inviteLinkInput.value.length);
            ok = document.execCommand('copy');
          } catch (e) { ok = false; }
          finally { inviteLinkInput.setAttribute('readonly', 'readonly'); }
        }
        // Nur bei echtem Erfolg Erfolg melden
        copyBtn.textContent = ok ? '\u2705' : '\u274C';
        if (!ok) inviteLinkInput.select();
        setTimeout(function() { copyBtn.textContent = '\uD83D\uDCCB'; }, 2000);
      });
    }

    // WhatsApp
    var waBtn = document.getElementById('lobby-wa-btn');
    if (waBtn) {
      waBtn.addEventListener('click', function() {
        var text = encodeURIComponent("Tritt meiner SOC-PANIC Session bei! Hier ist dein Login-Link: " + inviteLinkInput.value);
        var waUrl = 'https://wa.me/?text=' + text;

        // Auf dem Telefon NICHT in einem neuen Tab oeffnen: wa.me leitet von
        // dort in die WhatsApp-App weiter, und wer danach in den Browser
        // zurueckkehrt, landet in genau diesem Tab — der nach der Weiterleitung
        // leer ist und keinen Zurueck-Verlauf hat. Das Spiel steckt dann im
        // anderen Tab und ist praktisch unerreichbar.
        // Im selben Tab zu navigieren gibt dem Zurueck-Button etwas zu tun,
        // und die Sitzung im sessionStorage ueberlebt das.
        var istTouchGeraet = window.matchMedia && window.matchMedia('(pointer: coarse)').matches;
        if (istTouchGeraet) {
          window.location.href = waUrl;
        } else {
          // Am Rechner fuehrt der Link zu WhatsApp Web — dort ist ein eigener
          // Tab richtig, weil das Spiel sichtbar geoeffnet bleibt.
          window.open(waUrl, '_blank', 'noopener');
        }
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
    renderer.showDiceOverlay();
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
        }, 150);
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
