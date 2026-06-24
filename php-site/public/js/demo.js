/* ===================================================
   SOC-PANIC Digital Game – Demo / Tutorial Engine
   =================================================== */

(function () {
  'use strict';

  // ── SAMPLE CARD DATA ─────────────────────────────

  var DEMO_SOC_HAND = [
    {
      instance_id: 'demo-def-1', category: 'DEFENSE', title: 'Incident Response Team',
      icon: 'defense.png', cost: 5, tool_class: '',
      text: ['Sofortige Reaktion auf Sicherheitsvorfalle.', 'SOC erhalt +3 Punkte.'],
      footer: 'Einmalig', dice_effect: null
    },
    {
      instance_id: 'demo-tool-1', category: 'TOOL', title: 'EDR System',
      icon: 'tool.png', cost: 4, tool_class: '',
      text: ['Endpoint Detection & Response.', 'Erkennt verdachtige Aktivitaten auf Endgeraten.'],
      footer: 'Permanent', dice_effect: null
    },
    {
      instance_id: 'demo-evt-1', category: 'EVENT', title: 'KPI Terror',
      icon: 'event.png', cost: -2, tool_class: '',
      text: ['Management fordert sofortige KPI-Berichte.', 'SOC verliert 2 Punkte.'],
      footer: 'Einmalig', dice_effect: null
    }
  ];

  var DEMO_APT_HAND = [
    {
      instance_id: 'demo-apt-1', category: 'APT_TOOLS', title: 'Nmap Scan',
      icon: 'apttool.png', cost: 3, tool_class: 'RECON',
      text: ['Netzwerk-Scan zur Zielaufklarung.', 'Identifiziert offene Ports und Dienste.'],
      footer: 'Einmalig', dice_effect: null
    },
    {
      instance_id: 'demo-apt-2', category: 'APT_TOOLS', title: 'Mimikatz',
      icon: 'apttool.png', cost: 4, tool_class: 'LATERAL',
      text: ['Credential Dumping Tool.', 'Extrahiert Passworter aus dem Speicher.'],
      footer: 'Einmalig', dice_effect: null
    },
    {
      instance_id: 'demo-apt-3', category: 'APT_TOOLS', title: 'Ransomware',
      icon: 'apttool.png', cost: 5, tool_class: 'IMPACT',
      text: ['Verschlusselt alle erreichbaren Systeme.', 'SOC verliert 5 Punkte.'],
      footer: 'Einmalig', dice_effect: null
    }
  ];

  var DEMO_TARGET = {
    id: 'demo-target-1',
    title: 'Smash and Grab',
    points_per_stage: '+2 Punkte pro Stage',
    current_stage: 1,
    stages: [
      { index: 1, name: 'Reconnaissance', done: true, current: false, optional: false },
      { index: 2, name: 'Initial Access', done: false, current: true, optional: false },
      { index: 3, name: 'Lateral Movement', done: false, current: false, optional: false },
      { index: 4, name: 'Privilege Escalation', done: false, current: false, optional: true },
      { index: 5, name: 'Data Exfiltration', done: false, current: false, optional: false },
      { index: 6, name: 'Impact', done: false, current: false, optional: false }
    ]
  };

  var DEMO_TARGET_CHOICES = [
    {
      id: 'demo-tc-1', title: 'Smash and Grab',
      text: ['Schneller Angriff', 'Daten stehlen und verschwinden', '6 Stages'],
      footer: '6 Stages'
    },
    {
      id: 'demo-tc-2', title: 'Silent Persistence',
      text: ['Langfristige Infiltration', 'Unbemerkt im Netzwerk bleiben', '8 Stages'],
      footer: '8 Stages'
    },
    {
      id: 'demo-tc-3', title: 'Ransomware Blitz',
      text: ['Maximaler Schaden', 'Systeme verschlusseln', '5 Stages'],
      footer: '5 Stages'
    }
  ];

  // ── BOUGHT CARDS (added after shop step) ─────────

  var DEMO_SOC_BOUGHT = {
    instance_id: 'demo-def-2', category: 'DEFENSE', title: 'Firewall Upgrade',
    icon: 'defense.png', cost: 5, tool_class: '',
    text: ['Verbesserte Firewall-Regeln.', 'Blockiert bekannte Angriffsmuster.'],
    footer: 'Permanent', dice_effect: null
  };

  var DEMO_APT_BOUGHT = {
    instance_id: 'demo-apt-4', category: 'APT_TOOLS', title: 'Cobalt Strike',
    icon: 'apttool.png', cost: 4, tool_class: 'LATERAL',
    text: ['Command & Control Framework.', 'Ermoglicht laterale Bewegung im Netzwerk.'],
    footer: 'Einmalig', dice_effect: null
  };

  // ── BASE STATE FACTORY ──────────────────────────

  function makeBaseState(role) {
    var isSOC = role === 'SOC';
    return {
      status: 'PLAYING',
      room_code: 'DEMO',
      round_number: 1,
      phase: 'BUDGET',
      cost_multiplier: 1,
      players: [
        { id: 'demo-soc', name: 'Du (SOC)', role: 'SOC', points: 10, hand_count: 3, ready: true, phase_ready: false },
        { id: 'demo-apt', name: 'APT Bot', role: 'APT', points: 8, hand_count: 3, ready: true, phase_ready: false }
      ],
      my_player: {
        id: isSOC ? 'demo-soc' : 'demo-apt',
        name: isSOC ? 'Du (SOC)' : 'Du (APT)',
        role: role,
        points: isSOC ? 10 : 8,
        hand: isSOC ? DEMO_SOC_HAND.slice() : DEMO_APT_HAND.slice(),
        active_effects: [],
        phase_ready: false,
        switched_to_apt: false
      },
      apt_target: DEMO_TARGET,
      apt_target_choices: null,
      synergy_chain: [],
      income_breakdown: [
        { label: 'Basis-Einkommen', amount: 5 },
        { label: isSOC ? 'SOC-Bonus' : 'APT-Bonus', amount: 2 }
      ],
      log: [
        { timestamp: Date.now(), message: 'Budget-Phase gestartet', entry_type: 'system' },
        { timestamp: Date.now(), message: (isSOC ? 'SOC' : 'APT') + ' erhalt 7 Einkommen', entry_type: isSOC ? 'soc' : 'apt' }
      ]
    };
  }

  // ── STEP DEFINITIONS ─────────────────────────────

  function buildSOCSteps() {
    // Step 0: Welcome
    var s0 = makeBaseState('SOC');
    s0.phase = 'BUDGET';

    // Step 1: Setup waiting
    var s1 = makeBaseState('SOC');
    s1.phase = 'SETUP';

    // Step 2: Budget phase
    var s2 = makeBaseState('SOC');
    s2.phase = 'BUDGET';

    // Step 3: Advance to shop
    var s3 = makeBaseState('SOC');
    s3.phase = 'SHOP';

    // Step 4: Open shop panel
    var s4 = makeBaseState('SOC');
    s4.phase = 'SHOP';

    // Step 5: Buy card
    var s5 = makeBaseState('SOC');
    s5.phase = 'SHOP';
    s5.my_player.hand = DEMO_SOC_HAND.concat([DEMO_SOC_BOUGHT]);
    s5.my_player.points = 5;
    s5.players[0].points = 5;

    // Step 6: Advance to action
    var s6 = makeBaseState('SOC');
    s6.phase = 'ACTION';
    s6.my_player.hand = DEMO_SOC_HAND.concat([DEMO_SOC_BOUGHT]);
    s6.my_player.points = 5;
    s6.players[0].points = 5;

    // Step 7: Tap hand card (open overlay)
    var s7 = JSON.parse(JSON.stringify(s6));

    // Step 8: Play card from overlay
    var s8 = JSON.parse(JSON.stringify(s6));

    // Step 9: Effect explanation
    var s9 = JSON.parse(JSON.stringify(s6));
    s9.my_player.hand = [DEMO_SOC_HAND[1], DEMO_SOC_HAND[2], DEMO_SOC_BOUGHT];
    s9.my_player.points = 8;
    s9.players[0].points = 8;
    s9.my_player.active_effects = [
      { title: 'Incident Response Team', text: ['SOC erhalt +3 Punkte.'] }
    ];

    // Step 10: Advance to cleanup
    var s10 = JSON.parse(JSON.stringify(s9));
    s10.phase = 'ACTION';

    // Step 11: Cleanup summary
    var s11 = JSON.parse(JSON.stringify(s9));
    s11.phase = 'CLEANUP';
    s11.log = s11.log.concat([
      { timestamp: Date.now(), message: 'SOC spielt Incident Response Team', entry_type: 'soc' },
      { timestamp: Date.now(), message: 'SOC gewinnt 3 Punkte', entry_type: 'soc' }
    ]);

    // Step 12: Advance to next round
    var s12 = JSON.parse(JSON.stringify(s11));

    // Step 13: Counter demo
    var s13 = JSON.parse(JSON.stringify(s9));
    s13.phase = 'ACTION';
    s13.round_number = 2;

    // Step 14: Completion
    var s14 = JSON.parse(JSON.stringify(s9));
    s14.round_number = 2;
    s14.phase = 'BUDGET';

    return [
      {
        state: s0,
        instruction: { title: 'Willkommen zum SOC-PANIC Tutorial!', text: 'In diesem Demo-Modus lernst du die Grundlagen des Spiels aus SOC-Perspektive. Jede Phase wird Schritt fur Schritt erklart.', icon: '\uD83C\uDF93' },
        highlight: null, expectedAction: null, wrongActionHint: ''
      },
      {
        state: s1,
        instruction: { title: 'Setup-Phase', text: 'Im echten Spiel wahlt das APT-Team jetzt ein Angriffsziel. Als SOC wartest du hier kurz.', icon: '\u23F3' },
        highlight: null, expectedAction: null, autoAdvance: 2500, wrongActionHint: ''
      },
      {
        state: s2,
        instruction: { title: 'Budget-Phase', text: 'Jede Runde beginnt mit der Budget-Phase. Du erhaltst automatisch Punkte als Einkommen. Schau dir die Ubersicht oben an, dann klicke auf "Weiter zum Shop".', icon: '\uD83D\uDCB0' },
        highlight: '.phase-btn--primary', expectedAction: 'advancePhase', wrongActionHint: 'Klicke auf den orangen "Weiter zum Shop" Button unten.'
      },
      {
        state: s3,
        instruction: { title: 'Shop-Phase', text: 'Jetzt kannst du Karten kaufen! Offne zuerst den Shop-Bereich, indem du auf "Shop" klickst.', icon: '\uD83D\uDED2' },
        highlight: '.panel-toggle', expectedAction: null, detectPanelOpen: true, wrongActionHint: 'Klicke auf "Shop" um den Einkaufsbereich zu offnen.'
      },
      {
        state: s4,
        instruction: { title: 'Karte kaufen', text: 'Super! Wahle jetzt eine Kategorie im Shop aus, um eine Karte zu kaufen. Klicke z.B. auf "Defense".', icon: '\uD83D\uDED2' },
        highlight: '.shop-grid', expectedAction: 'buyCard', wrongActionHint: 'Klicke auf eine Kategorie im Shop (z.B. Defense).'
      },
      {
        state: s5,
        instruction: { title: 'Karte gekauft!', text: 'Du hast eine neue Defense-Karte gekauft! Sie ist jetzt in deiner Hand. Klicke auf "Einkauf beenden" um zur Aktionsphase zu wechseln.', icon: '\u2705' },
        highlight: '.phase-btn--primary', expectedAction: 'advancePhase', wrongActionHint: 'Klicke auf "Einkauf beenden" um weiterzumachen.'
      },
      {
        state: s6,
        instruction: { title: 'Aktionsphase', text: 'In der Aktionsphase kannst du Karten spielen. Tippe auf eine Handkarte, um die Details zu sehen.', icon: '\u26A1' },
        highlight: '.mini-grid', expectedAction: null, detectOverlayOpen: true, wrongActionHint: 'Tippe auf eine deiner Handkarten.'
      },
      {
        state: s7,
        instruction: { title: 'Karte spielen', text: 'Klicke jetzt auf "Karte spielen" im Popup, um die Karte einzusetzen.', icon: '\u26A1' },
        highlight: null, expectedAction: 'playCard', wrongActionHint: 'Klicke auf "Karte spielen" im Karten-Popup.'
      },
      {
        state: s9,
        instruction: { title: 'Effekt ausgefuhrt!', text: 'Die Karte wurde gespielt und ihr Effekt aktiviert! Unter "Aktive SOC-Effekte" siehst du laufende Effekte. Effekte konnen Punkte geben, den Gegner schwachen oder permanente Boni gewahren.', icon: '\uD83C\uDF1F' },
        highlight: null, expectedAction: null, wrongActionHint: ''
      },
      {
        state: s10,
        instruction: { title: 'Runde beenden', text: 'Du hast deine Aktionen fur diese Runde erledigt. Klicke auf "Runde beenden" um zur Cleanup-Phase zu wechseln.', icon: '\u27A1\uFE0F' },
        highlight: '.phase-btn--primary', expectedAction: 'advancePhase', wrongActionHint: 'Klicke auf "Runde beenden".'
      },
      {
        state: s11,
        instruction: { title: 'Cleanup-Phase', text: 'Hier siehst du eine Zusammenfassung der Runde. Uberschussige Handkarten (mehr als 7) mussten abgeworfen werden. Klicke "Nachste Runde" um fortzufahren.', icon: '\uD83D\uDDD1\uFE0F' },
        highlight: '.phase-btn--primary', expectedAction: 'advancePhase', wrongActionHint: 'Klicke auf "Nachste Runde".'
      },
      {
        state: s13,
        instruction: { title: 'Konter-Mechanik', text: 'Wenn der Gegner eine Karte spielt, erscheint ein Konter-Fenster. Du kannst dann mit einer passenden Handkarte kontern oder ablehnen. Klicke "Weiter" um dies zu uberspringen.', icon: '\uD83D\uDEE1\uFE0F' },
        highlight: null, expectedAction: null, wrongActionHint: ''
      },
      {
        state: s14,
        instruction: { title: 'Tutorial abgeschlossen!', text: 'Du kennst jetzt die Grundlagen von SOC-PANIC! Budget sammeln, Karten kaufen, Karten spielen und Konter einsetzen. Viel Spass beim Spielen!', icon: '\uD83C\uDF89' },
        highlight: null, expectedAction: null, isFinal: true, wrongActionHint: ''
      }
    ];
  }

  function buildAPTSteps() {
    // Step 0: Welcome
    var s0 = makeBaseState('APT');
    s0.phase = 'BUDGET';

    // Step 1: Target choice
    var s1 = makeBaseState('APT');
    s1.phase = 'SETUP';
    s1.apt_target = null;
    s1.apt_target_choices = DEMO_TARGET_CHOICES;

    // Step 2: Target chosen
    var s2 = makeBaseState('APT');
    s2.phase = 'BUDGET';

    // Step 3: Advance to shop
    var s3 = makeBaseState('APT');
    s3.phase = 'SHOP';

    // Step 4: Open shop panel
    var s4 = makeBaseState('APT');
    s4.phase = 'SHOP';

    // Step 5: Buy card
    var s5 = makeBaseState('APT');
    s5.phase = 'SHOP';
    s5.my_player.hand = DEMO_APT_HAND.concat([DEMO_APT_BOUGHT]);
    s5.my_player.points = 4;
    s5.players[1].points = 4;

    // Step 6: Advance to action
    var s6 = makeBaseState('APT');
    s6.phase = 'ACTION';
    s6.my_player.hand = DEMO_APT_HAND.concat([DEMO_APT_BOUGHT]);
    s6.my_player.points = 4;
    s6.players[1].points = 4;
    s6.synergy_chain = [];

    // Step 7: Play RECON card -> synergy
    var s7 = JSON.parse(JSON.stringify(s6));

    // Step 8: Synergy explanation
    var s8 = JSON.parse(JSON.stringify(s6));
    s8.my_player.hand = [DEMO_APT_HAND[1], DEMO_APT_HAND[2], DEMO_APT_BOUGHT];
    s8.synergy_chain = ['RECON'];

    // Step 9: Target tracker / advance stage
    var s9 = JSON.parse(JSON.stringify(s8));
    s9.apt_target = JSON.parse(JSON.stringify(DEMO_TARGET));
    s9.apt_target.current_stage = 2;
    s9.apt_target.stages[1].done = true;
    s9.apt_target.stages[1].current = false;
    s9.apt_target.stages[2].current = true;

    // Step 10: Advance to cleanup
    var s10 = JSON.parse(JSON.stringify(s9));
    s10.phase = 'ACTION';

    // Step 11: Cleanup
    var s11 = JSON.parse(JSON.stringify(s9));
    s11.phase = 'CLEANUP';
    s11.log = s11.log.concat([
      { timestamp: Date.now(), message: 'APT spielt Nmap Scan', entry_type: 'apt' },
      { timestamp: Date.now(), message: 'Synergie: RECON aktiviert', entry_type: 'apt' },
      { timestamp: Date.now(), message: 'APT erreicht Stage 2', entry_type: 'apt' }
    ]);

    // Step 12: Advance next round
    var s12 = JSON.parse(JSON.stringify(s11));

    // Step 13: Completion
    var s13 = JSON.parse(JSON.stringify(s9));
    s13.round_number = 2;
    s13.phase = 'BUDGET';

    return [
      {
        state: s0,
        instruction: { title: 'Willkommen zum APT Tutorial!', text: 'Lerne die Grundlagen des Spiels aus APT-Perspektive. Du bist der Angreifer und versuchst, ein Ziel zu kompromittieren.', icon: '\uD83C\uDF93' },
        highlight: null, expectedAction: null, wrongActionHint: ''
      },
      {
        state: s1,
        instruction: { title: 'Zielauswahl', text: 'Als APT-Team wahlst du zu Beginn ein Angriffsziel. Jedes Ziel hat unterschiedlich viele Stages. Klicke auf ein Ziel!', icon: '\uD83C\uDFAF' },
        highlight: '.scenario-grid', expectedAction: 'chooseTarget', wrongActionHint: 'Klicke auf eine der Zielkarten.'
      },
      {
        state: s2,
        instruction: { title: 'Budget-Phase', text: 'Dein Ziel ist gewahlt! In der Budget-Phase erhaltst du automatisch Punkte. Klicke auf "Weiter zum Shop".', icon: '\uD83D\uDCB0' },
        highlight: '.phase-btn--primary', expectedAction: 'advancePhase', wrongActionHint: 'Klicke auf "Weiter zum Shop".'
      },
      {
        state: s3,
        instruction: { title: 'Shop-Phase', text: 'Offne den Shop, um APT-Tools zu kaufen. Klicke auf "Shop".', icon: '\uD83D\uDED2' },
        highlight: '.panel-toggle', expectedAction: null, detectPanelOpen: true, wrongActionHint: 'Klicke auf "Shop" um den Bereich zu offnen.'
      },
      {
        state: s4,
        instruction: { title: 'APT Tool kaufen', text: 'Kaufe ein APT Tool! Verschiedene Klassen (RECON, LATERAL, IMPACT) erfullen unterschiedliche Zwecke in der Synergie-Kette.', icon: '\uD83D\uDED2' },
        highlight: '.shop-grid', expectedAction: 'buyCard', wrongActionHint: 'Klicke auf eine Kategorie im Shop.'
      },
      {
        state: s5,
        instruction: { title: 'Karte gekauft!', text: 'Neues Tool in der Hand! Klicke auf "Einkauf beenden".', icon: '\u2705' },
        highlight: '.phase-btn--primary', expectedAction: 'advancePhase', wrongActionHint: 'Klicke auf "Einkauf beenden".'
      },
      {
        state: s6,
        instruction: { title: 'Aktionsphase', text: 'Spiele eine APT-Tool Karte! Tippe auf "Nmap Scan" (RECON) in deiner Hand, dann klicke "Karte spielen".', icon: '\u26A1' },
        highlight: '.mini-grid', expectedAction: 'playCard', detectOverlayOpen: true, wrongActionHint: 'Tippe auf eine Handkarte und dann "Karte spielen".'
      },
      {
        state: s8,
        instruction: { title: 'Synergie-Kette!', text: 'RECON ist jetzt aktiv! Die Synergie-Kette besteht aus RECON, LATERAL und IMPACT. Wenn alle drei aktiv sind, erhaltst du einen Bonus! Beachte die Anzeige oben.', icon: '\uD83D\uDD17' },
        highlight: '.synergy-chain', expectedAction: null, wrongActionHint: ''
      },
      {
        state: s9,
        instruction: { title: 'Stage vorrucken', text: 'Mit genug Fortschritt kannst du eine Stage im Angriffsziel vorrucken. Der "Stage +1" Button bringt dich naher ans Ziel. Klicke "Weiter".', icon: '\uD83C\uDFAF' },
        highlight: '.target-panel', expectedAction: null, wrongActionHint: ''
      },
      {
        state: s10,
        instruction: { title: 'Runde beenden', text: 'Klicke auf "Runde beenden".', icon: '\u27A1\uFE0F' },
        highlight: '.phase-btn--primary', expectedAction: 'advancePhase', wrongActionHint: 'Klicke auf "Runde beenden".'
      },
      {
        state: s11,
        instruction: { title: 'Cleanup-Phase', text: 'Die Rundenzusammenfassung zeigt alle Aktionen. Klicke "Nachste Runde".', icon: '\uD83D\uDDD1\uFE0F' },
        highlight: '.phase-btn--primary', expectedAction: 'advancePhase', wrongActionHint: 'Klicke auf "Nachste Runde".'
      },
      {
        state: s13,
        instruction: { title: 'Tutorial abgeschlossen!', text: 'Du kennst jetzt die APT-Grundlagen! Ziel wahlen, Tools kaufen, Synergie-Kette aufbauen und Stages vorrucken. Viel Spass beim Hacken!', icon: '\uD83C\uDF89' },
        highlight: null, expectedAction: null, isFinal: true, wrongActionHint: ''
      }
    ];
  }

  // ── DEMO ENGINE ──────────────────────────────────

  function DemoEngine(role) {
    this.role = role;
    this.steps = role === 'SOC' ? buildSOCSteps() : buildAPTSteps();
    this.currentStep = 0;
    this._savedAPI = {};
    this._hintTimer = null;
    this._autoTimer = null;
    this._panelObserver = null;
    this._overlayObserver = null;
  }

  DemoEngine.prototype.start = function () {
    // Hide lobby
    var inner = document.querySelector('.inner');
    if (inner) inner.style.display = 'none';

    document.body.classList.add('demo-active');

    this._installInterceptor();
    this._renderStep();
  };

  DemoEngine.prototype.stop = function () {
    this._restoreAPI();
    this._removeOverlay();
    this._clearTimers();

    document.body.classList.remove('demo-active');

    // Show lobby again
    var inner = document.querySelector('.inner');
    if (inner) {
      inner.style.display = '';
      inner.className = 'inner inner--lobby';
    }

    // Remove demo role choice if present
    var choice = document.getElementById('demo-role-choice');
    if (choice) choice.remove();

    // Re-render lobby content
    var lobbyCreate = document.getElementById('lobby-create');
    if (lobbyCreate) lobbyCreate.classList.remove('hidden');
  };

  DemoEngine.prototype.advance = function () {
    this._clearTimers();
    this.currentStep++;
    if (this.currentStep >= this.steps.length) {
      this.stop();
      return;
    }
    this._renderStep();
  };

  DemoEngine.prototype._renderStep = function () {
    var step = this.steps[this.currentStep];
    if (!step) return;

    // Render the game state
    window.gameRenderer.renderState(step.state);

    // Ensure .inner is visible (start() hides it to remove the lobby)
    var inner = document.querySelector('.inner');
    if (inner) inner.style.display = '';

    // Render tutorial overlay (into body, outside .inner)
    this._renderOverlay(step);

    // Highlight element
    if (step.highlight) {
      this._highlightElement(step.highlight);
    }

    // Auto-advance if specified
    if (step.autoAdvance) {
      var self = this;
      this._autoTimer = setTimeout(function () {
        self.advance();
      }, step.autoAdvance);
    }

    // Watch for panel open
    if (step.detectPanelOpen) {
      this._watchPanelOpen();
    }

    // Watch for overlay open (card detail popup)
    if (step.detectOverlayOpen && !step.expectedAction) {
      this._watchOverlayOpen();
    }
  };

  DemoEngine.prototype._installInterceptor = function () {
    var api = window.gameAPI;
    var self = this;
    var methods = [
      'buyCard', 'playCard', 'advancePhase', 'chooseTarget',
      'advanceStage', 'rollDice', 'counter', 'declineCounter',
      'discard', 'connect', 'send', 'ready', 'endGame'
    ];

    methods.forEach(function (name) {
      if (typeof api[name] === 'function') {
        self._savedAPI[name] = api[name].bind(api);
        api[name] = function () {
          self._handleAction(name, Array.prototype.slice.call(arguments));
        };
      }
    });
  };

  DemoEngine.prototype._restoreAPI = function () {
    var api = window.gameAPI;
    var self = this;
    Object.keys(this._savedAPI).forEach(function (name) {
      api[name] = self._savedAPI[name];
    });
    this._savedAPI = {};
  };

  DemoEngine.prototype._handleAction = function (name, args) {
    var step = this.steps[this.currentStep];
    if (!step) return;

    if (step.expectedAction === name) {
      // Close overlay if open
      var overlay = document.getElementById('card-overlay');
      if (overlay) {
        overlay.classList.remove('active');
        overlay.setAttribute('aria-hidden', 'true');
      }
      this.advance();
    } else {
      this._showHint(step.wrongActionHint || 'Diese Aktion ist im Demo-Modus nicht verfugbar.');
    }
  };

  DemoEngine.prototype._renderOverlay = function (step) {
    this._removeOverlay();

    var banner = document.createElement('div');
    banner.className = 'demo-banner';
    banner.id = 'demo-banner';

    var inst = step.instruction;
    var totalSteps = this.steps.length;
    var current = this.currentStep;

    // Progress dots
    var dots = '';
    for (var i = 0; i < totalSteps; i++) {
      var cls = 'demo-progress-dot';
      if (i < current) cls += ' done';
      else if (i === current) cls += ' current';
      dots += '<span class="' + cls + '"></span>';
    }

    var actionsHtml = '<div class="demo-banner-actions">';
    if (step.isFinal) {
      actionsHtml += '<button class="demo-btn-next" id="demo-btn-back">Zuruck zur Lobby</button>';
    } else if (!step.autoAdvance) {
      actionsHtml += '<button class="demo-btn-next" id="demo-btn-next">Weiter</button>';
    }
    actionsHtml += '<button class="demo-btn-exit" id="demo-btn-exit">Demo beenden</button>';
    actionsHtml += '</div>';

    banner.innerHTML =
      '<div class="demo-banner-icon">' + (inst.icon || '') + '</div>' +
      '<div class="demo-banner-body">' +
        '<div class="demo-banner-title">' + this._esc(inst.title) + '</div>' +
        '<div class="demo-banner-text">' + this._esc(inst.text) + '</div>' +
        '<div class="demo-progress">' + dots + '</div>' +
        actionsHtml +
      '</div>';

    document.body.appendChild(banner);

    var self = this;
    var nextBtn = document.getElementById('demo-btn-next');
    var backBtn = document.getElementById('demo-btn-back');
    var exitBtn = document.getElementById('demo-btn-exit');

    if (nextBtn) {
      nextBtn.addEventListener('click', function () { self.advance(); });
    }
    if (backBtn) {
      backBtn.addEventListener('click', function () { self.stop(); });
    }
    if (exitBtn) {
      exitBtn.addEventListener('click', function () { self.stop(); });
    }
  };

  DemoEngine.prototype._removeOverlay = function () {
    var banner = document.getElementById('demo-banner');
    if (banner) banner.remove();

    // Remove highlights
    document.querySelectorAll('.demo-highlight').forEach(function (el) {
      el.classList.remove('demo-highlight');
    });

    // Remove hint toast
    var toast = document.querySelector('.demo-hint-toast');
    if (toast) toast.remove();

    // Disconnect observers
    if (this._panelObserver) {
      this._panelObserver.disconnect();
      this._panelObserver = null;
    }
    if (this._overlayObserver) {
      this._overlayObserver.disconnect();
      this._overlayObserver = null;
    }
  };

  DemoEngine.prototype._highlightElement = function (selector) {
    requestAnimationFrame(function () {
      var el = document.querySelector(selector);
      if (el) el.classList.add('demo-highlight');
    });
  };

  DemoEngine.prototype._showHint = function (text) {
    if (!text) return;

    // Remove existing
    var existing = document.querySelector('.demo-hint-toast');
    if (existing) existing.remove();

    var toast = document.createElement('div');
    toast.className = 'demo-hint-toast';
    toast.textContent = text;
    document.body.appendChild(toast);

    requestAnimationFrame(function () {
      toast.classList.add('active');
    });

    clearTimeout(this._hintTimer);
    this._hintTimer = setTimeout(function () {
      toast.classList.remove('active');
      setTimeout(function () { toast.remove(); }, 300);
    }, 3000);
  };

  DemoEngine.prototype._watchPanelOpen = function () {
    var self = this;
    var panel = document.querySelector('.panel-collapsible');
    if (!panel) return;

    // If panel is already open, advance
    if (!panel.classList.contains('collapsed')) {
      self.advance();
      return;
    }

    this._panelObserver = new MutationObserver(function (mutations) {
      for (var i = 0; i < mutations.length; i++) {
        if (mutations[i].attributeName === 'class') {
          if (!panel.classList.contains('collapsed')) {
            self._panelObserver.disconnect();
            self._panelObserver = null;
            self.advance();
            return;
          }
        }
      }
    });

    this._panelObserver.observe(panel, { attributes: true, attributeFilter: ['class'] });
  };

  DemoEngine.prototype._watchOverlayOpen = function () {
    var self = this;
    var overlay = document.getElementById('card-overlay');
    if (!overlay) return;

    this._overlayObserver = new MutationObserver(function (mutations) {
      for (var i = 0; i < mutations.length; i++) {
        if (mutations[i].attributeName === 'class') {
          if (overlay.classList.contains('active')) {
            self._overlayObserver.disconnect();
            self._overlayObserver = null;
            self.advance();
            return;
          }
        }
      }
    });

    this._overlayObserver.observe(overlay, { attributes: true, attributeFilter: ['class'] });
  };

  DemoEngine.prototype._clearTimers = function () {
    clearTimeout(this._hintTimer);
    clearTimeout(this._autoTimer);
    if (this._panelObserver) {
      this._panelObserver.disconnect();
      this._panelObserver = null;
    }
    if (this._overlayObserver) {
      this._overlayObserver.disconnect();
      this._overlayObserver = null;
    }
  };

  DemoEngine.prototype._esc = function (str) {
    if (!str) return '';
    var div = document.createElement('div');
    div.textContent = String(str);
    return div.innerHTML;
  };

  // ── LOBBY INTEGRATION ────────────────────────────

  document.addEventListener('DOMContentLoaded', function () {
    var demoBtn = document.getElementById('demo-start-btn');
    if (!demoBtn) return;

    demoBtn.addEventListener('click', function () {
      // Check if role choice already exists
      var existing = document.getElementById('demo-role-choice');
      if (existing) { existing.remove(); return; }

      // Create inline role picker
      var choiceDiv = document.createElement('div');
      choiceDiv.id = 'demo-role-choice';
      choiceDiv.className = 'demo-role-choice';
      choiceDiv.innerHTML =
        '<div class="demo-role-choice-title">Perspektive wahlen:</div>' +
        '<div class="demo-role-choice-grid">' +
          '<div class="role-card role-card--soc" id="demo-pick-soc">' +
            '<div class="role-card-icon">&#128737;</div>' +
            '<div class="role-card-title">SOC Team</div>' +
            '<div class="role-card-desc">Verteidiger-Tutorial</div>' +
          '</div>' +
          '<div class="role-card role-card--apt" id="demo-pick-apt">' +
            '<div class="role-card-icon">&#128128;</div>' +
            '<div class="role-card-title">APT Team</div>' +
            '<div class="role-card-desc">Angreifer-Tutorial</div>' +
          '</div>' +
        '</div>';

      demoBtn.parentElement.after(choiceDiv);

      document.getElementById('demo-pick-soc').addEventListener('click', function () {
        choiceDiv.remove();
        var engine = new DemoEngine('SOC');
        engine.start();
      });

      document.getElementById('demo-pick-apt').addEventListener('click', function () {
        choiceDiv.remove();
        var engine = new DemoEngine('APT');
        engine.start();
      });
    });
  });

})();
