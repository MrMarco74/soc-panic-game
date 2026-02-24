# SOC-PANIC: Complete Game Rules & Mechanics Reference (LLM Training Document)

## 1. Game Overview

SOC-PANIC is a cybersecurity-themed asymmetric card game. One player controls an **APT** (Advanced Persistent Threat) attacker trying to complete a multi-stage cyber attack. The other player(s) control the **SOC** (Security Operations Center) team trying to defend the organization and stop the attacker. The game simulates real-world cybersecurity scenarios with German-language flavor text.

**Players**: 2 (1 APT, 1 SOC). Optional observers: GM (Game Master), CYREM (Crisis Exercise Moderator).
**Duration**: Up to 8 rounds, or until a win condition is met.
**Victory**: Points-based with objective completion. The team with more points at game end wins, but certain conditions trigger early victory.

---

## 2. Game Setup

### Starting Resources
| Role | Starting Points | Income per Round | Initial Cards |
|------|----------------|------------------|---------------|
| SOC  | 50             | +8               | 3 TOOL cards (SOC Lead), 1 hidden INSIDER card per SOC player |
| APT  | 10             | +6               | 5 APT_TOOLS cards, 1 APT TARGET card (chosen from 2 drawn) |

### Setup Sequence
1. Create shuffled decks for all 7 card categories
2. APT draws 2 cards from APT_TARGETS deck, selects 1, discards the other
3. APT draws 5 cards from APT_TOOLS deck into hand
4. SOC Lead (first SOC player) draws 3 TOOL cards into hand
5. Each SOC player draws 1 hidden INSIDER card (stored separately, not in hand)
6. Game transitions from SETUP phase to BUDGET phase

---

## 3. Round Structure

Each round follows 4 phases in strict order:

### Phase 1: BUDGET
- SOC players receive +8 points each (unless they've switched to APT side via insider betrayal)
- APT receives +6 points
- Players who switched to APT via insider mechanic receive APT income (+6) instead of SOC income (+8)

### Phase 2: SHOP
- Players may buy cards from available decks by spending points
- Cost = base_cost * cost_multiplier (default multiplier is 1.0, can be doubled by MANAGEMENT cards)

**Shop Access Rules:**
| Role | Can Buy |
|------|---------|
| SOC  | DEFENSE, TOOL, EVENT, MANAGEMENT |
| APT  | APT_TOOLS, EVENT, INSIDER, MANAGEMENT |
| Switched SOC (insider triggered) | Same as APT |
| GM/CYREM | Cannot buy |

**Shop Costs:**
| Category | Base Cost |
|----------|-----------|
| DEFENSE  | 5 points  |
| TOOL     | 4 points  |
| EVENT    | 3 points  |
| MANAGEMENT | 3 points |
| APT_TOOLS | 4 points |
| INSIDER  | 4 points  |

**Deck Recycling**: If a shop deck is empty, all played cards of that category (from all players' played_cards piles) are shuffled back into the deck. If still empty after recycling, no cards can be bought from that category.

### Phase 3: ACTION
- Players play cards from their hand
- Cards have different effects depending on category (see Card Categories below)
- APT can advance target stages
- Playing a card: removes it from hand, adds to played_cards pile, then triggers its effect
- Cards can ONLY be played during the ACTION phase
- Win conditions are checked after every card play

### Phase 4: CLEANUP
- Cost multiplier resets to 1.0
- Synergy chain resets to empty
- All unresolved pending actions (counter windows, dice rolls) are auto-resolved
- If hand exceeds 7 cards, player must discard down to 7

### End of Round
After CLEANUP, the game checks win conditions. If no winner:
- If current round < 8: increment round number, start new BUDGET phase
- If current round = 8: apply insider penalties, then determine winner

---

## 4. Card Categories

### 4.1 APT TARGETS (8 cards)
The APT's win condition card. Defines 6 stages (0-5) that the APT must progress through. Each stage has a name and may be optional.

**Stage Mechanics:**
- APT starts at stage 0 after choosing a target
- Each stage advancement grants: (points_per_stage * new_stage_number) points
- Required stages MUST be completed in order; optional stages can be skipped
- APT wins instantly if they reach the final REQUIRED stage (highest non-optional stage)
- APT can only play certain APT_TOOLS if their current stage meets the card's requires_target_stage

**All 8 Targets:**

| ID | Target | Points/Stage | Stages (0-5) | Final Required Stage |
|----|--------|-------------|---------------|---------------------|
| apt_target_smash_and_grab | Smash and Grab | +5 | Infiltration, Recon, Backdoor(opt), Exfil, Cryptotrojaner, Losegeld(opt) | 4 |
| apt_target_money_laundering | Money Laundering | +5 | Phishing, Recon, Backdoor(opt), Lateral Movement, Data Manipulation, Licht aus(opt) | 4 |
| apt_target_supply_chain | Supply Chain Compromise | +6 | Initial Compromise, Zielidentifikation, Persistenz in Partner-Systemen, Manipulation von Updates/Artefakten, Lieferanten-Infiltration, Widerruf(opt) | 4 |
| apt_target_ip_theft | Steal Intellectual Property | +5 | Initial Access, Map IP Locations, Create Covert Channels, Creep-Lateral to Research, Bulk Exfiltration, Monetarisierung(opt) | 4 |
| apt_target_ransom_cloud | Ransom the Cloud | +6 | Cloud Access, Identify Critical Resources, Deploy Encrypt Mechanism, Snapshot/Exfil, Escalate Privileges, Service Disruption(opt) | 4 |
| apt_target_sabotage_ics | Sabotage ICS/OT | +8 | Initial Access, Recon Physical/Logical, Lateral Movement to OT, Disrupt Monitoring, Manipulate Control Logic, Kaskadierende Ausfalle(opt) | 4 |
| apt_target_credential_harvesting | Credential Harvesting & Privilege Escalation | +4 | Initial Phishing, Target Admin Vectors, Harvest Credentials, Escalate Privileges, Access High-Value Accounts, Sell Credentials(opt) | 4 |
| apt_target_long_game | Long Game -- Silent Persistence | +3 | Quiet Initial Compromise, Lateral Recon, Re-establish Persistence, Low-Profile Access, Covert Data Collection, Full Objectives(opt) | 4 |

**Strategic Note:** Higher points-per-stage targets (Sabotage ICS/OT at +8) give more points but are harder to reach. Lower ones (Long Game at +3) are easier but less rewarding. Stage 5 is always optional -- reaching Stage 4 wins the game for all targets.

### 4.2 APT_TOOLS (39 cards, costs 3-16)
APT attack cards that deal direct damage to SOC players.

**Mechanics:**
- When played, each SOC player loses points equal to the card's cost value
- Creates a 15-second counter window for SOC to potentially block
- Has a `tool_class` (RECON, LATERAL, or IMPACT) and a `requires_target_stage` minimum
- Tracks synergy chain for bonus points

**Tool Classes and Stage Requirements:**

| Tool Class | Stage Required | Purpose |
|------------|---------------|---------|
| RECON      | 0+            | Initial reconnaissance tools |
| LATERAL    | 1+            | Lateral movement and escalation |
| IMPACT     | 2+            | High-damage tools for final stages |

**Synergy Chain Bonus:**
- The game tracks a synergy_chain list of tool_classes played this round
- If the chain contains RECON -> LATERAL -> IMPACT (in order, not necessarily consecutive), APT earns +5 bonus points
- The chain resets after completion, allowing another chain in the same round
- The chain also resets every CLEANUP phase

**Complete APT_TOOLS Card List:**

RECON tools (stage 0+, 10 cards):
| ID | Title | Cost | Footer |
|----|-------|------|--------|
| apt_tool_eternal_recon_scanner | Eternal Recon Scanner | 4 | Kosten: 4 Punkte |
| apt_tool_c2_beacon | Command & Control Beacon | 5 | Kosten: 5 Punkte |
| apt_tool_credential_spray_bot | Credential Spray Bot | 4 | Kosten: 4 Punkte |
| apt_tool_dns_tunnel_builder | DNS Tunnel Builder | 5 | Kosten: 5 Punkte |
| apt_tool_phishing_auto_forge | Phishing Auto-Forge | 4 | Kosten: 4 Punkte |
| apt_tool_stealth_port_scanner | Stealth Port Scanner | 3 | Kosten: 3 Punkte |
| apt_tool_malvertising_injector | Malvertising Injector | 4 | Kosten: 4 Punkte |
| apt_tool_browser_token_extractor | Browser Token Extractor | 4 | Kosten: 4 Punkte |
| apt_tool_smb_ghost_mapper | SMB Ghost Mapper | 3 | Kosten: 3 Punkte |
| apt_tool_wifi_evil_twin_kit | WiFi Evil Twin Kit | 4 | Kosten: 4 Punkte |

LATERAL tools (stage 1+, 23 cards):
| ID | Title | Cost | Footer |
|----|-------|------|--------|
| apt_tool_shadow_keylogger | Shadow - Keylogger | 6 | Kosten: 6 Punkte |
| apt_tool_token_hijacker | Token Hijacker | 8 | Kosten: 8 Punkte |
| apt_tool_dll_ghost_injection | DLL Ghost Injection | 9 | Kosten: 9 Punkte |
| apt_tool_zeroday_exploiter | Zeroday Exploiter | 11 | Kosten: 11 Punkte |
| apt_tool_proxy_chain_cloaker | Proxy Chain Cloaker | 6 | Kosten: 6 Punkte |
| apt_tool_fileless_execution_kit | Fileless Execution Kit | 8 | Kosten: 8 Punkte |
| apt_tool_privesc_booster | PrivEsc Booster | 7 | Kosten: 7 Punkte |
| apt_tool_backdoor_injector | Backdoor Injector | 7 | Kosten: 7 Punkte |
| apt_tool_memory_scraper | Memory Scraper | 7 | Kosten: 7 Punkte |
| apt_tool_log_tamper_master | Log Tamper Master | 6 | Kosten: 6 Punkte |
| apt_tool_rootkit_forge | Rootkit Forge | 11 | Kosten: 11 Punkte |
| apt_tool_golden_ticket_crafter | Golden Ticket Crafter | 11 | Kosten: 11 Punkte |
| apt_tool_ssh_key_siphoner | SSH Key Siphoner | 8 | Kosten: 8 Punkte |
| apt_tool_registry_backdoor_dropper | Registry Backdoor Dropper | 6 | Kosten: 6 Punkte |
| apt_tool_encrypted_payload_splitter | Encrypted Payload Splitter | 7 | Kosten: 7 Punkte |
| apt_tool_reverse_shell_factory | Reverse Shell Factory | 9 | Kosten: 9 Punkte |
| apt_tool_exploit_pack_loader | Exploit Pack Loader | 8 | Kosten: 8 Punkte |
| apt_tool_api_token_stealer | API Token Stealer | 6 | Kosten: 6 Punkte |
| apt_tool_process_masquerader | Process Masquerader | 7 | Kosten: 7 Punkte |
| apt_tool_stealth_usb_dropper | Stealth USB Dropper | 6 | Kosten: 6 Punkte |
| apt_tool_encrypted_c2_rotator | Encrypted C2 Rotator | 6 | Kosten: 6 Punkte |
| apt_tool_session_replay_injector | Session Replay Injector | 6 | Kosten: 6 Punkte |
| apt_tool_encrypted_payload_stager | Encrypted Payload Stager | 7 | Kosten: 7 Punkte |

IMPACT tools (stage 2+, 6 cards):
| ID | Title | Cost | Footer |
|----|-------|------|--------|
| apt_tool_log_wiper_pro | Log-Wiper Pro | 10 | Kosten: 10 Punkte |
| apt_tool_data_exfil_compressor | Data Exfil Compressor | 13 | Kosten: 13 Punkte |
| apt_tool_shadow_copy_remover | Shadow Copy Remover | 10 | Kosten: 10 Punkte |
| apt_tool_lnk_dropper | LNK Dropper | 10 | Kosten: 10 Punkte |
| apt_tool_supply_chain_poisoner | Supply-Chain Poisoner | 16 | Kosten: 16 Punkte |
| apt_tool_firmware_patch_inserter | Firmware Patch Inserter | 13 | Kosten: 13 Punkte |

### 4.3 DEFENSE (17 cards, costs -4 to -13)
SOC defensive cards that grant points when played.

**Mechanics:**
- Cost is negative (e.g., -4, -8, -13)
- When played, SOC gains |cost| points (absolute value)
- No counter window, no special effects -- pure point generation

**Complete DEFENSE Card List:**
| ID | Card | Point Gain | Footer |
|----|------|-----------|--------|
| defense_incident_response_team | Incident Response Team | +13 | Koordinierte Verteidigung |
| defense_network_segmentation | Network Segmentation | +13 | Begrenzung der Angriffsflache |
| defense_secure_backup_restore | Secure Backup Restore | +13 | Datenwiederherstellung |
| defense_siem_playbook_update | SIEM Playbook Update | +4 | Optimierte Erkennungsregeln |
| defense_firewall_hardening | Firewall Hardening | +4 | Optimierung der Perimeter-Sicherheit |
| defense_tiered_access | Tiered Access Model | +4 | Sicherheitsarchitektur |
| defense_mfa_rollout | MFA Rollout | +4 | Identitatshartung |
| defense_risk_assessment_workshop | Risk Assessment Workshop | +4 | Bewertung von Bedrohungen |
| defense_threat_intel_feed | Threat Intelligence Feed | +4 | Informationsvorsprung |
| defense_phishing_awareness_training | Phishing Awareness Training | +4 | Sicherheitskultur |
| defense_baseline_alerting | Baseline Alerting | +4 | Verhaltensanalyse |
| defense_correlation_engine_tuning | Correlation Engine Tuning | +4 | Alert-Tuning |
| defense_forensic_snapshot | Forensic Snapshot | +8 | Digitale Spurensicherung |
| defense_endpoint_rollback | Endpoint Rollback | +8 | Automatisierte Wiederherstellung |
| defense_honeypot_trigger | Honeypot Trigger | +8 | Aktiver Tauschungsmechanismus |
| defense_traffic_anomaly_detection | Traffic Anomaly Detection | +8 | Netzwerkuberwachung |
| defense_incident_simulation_game | Incident Simulation Game | +4 | Trainingsmassnahme |

### 4.4 TOOL (30 cards, costs 5-20)
SOC utility cards with active/persistent effects. These are the primary counter cards against APT_TOOLS, INSIDER, and MANAGEMENT cards.

**Mechanics:**
- When played, SOC pays the card's cost in points
- Card is added to the player's active_effects list (persistent)
- May have immediate effects (point changes, negate abilities, draw cards)
- Can be used to counter specific opponent cards during counter windows
- SOC Lead starts with 3 TOOL cards

**Effect Types:**
- `PointChange`: Modify SOC or APT points
- `NegateNext`: Block the next card of a specific type (BUG, INSIDER, EVENT)
- `DrawCard`: Draw additional cards
- `RevealCard`: Reveal opponent's cards

**Counter Matching:**
Each TOOL card has a slug/id that can match counter requirements from INSIDER, MANAGEMENT, and APT_TOOLS card footers. The matching checks: card slug, card title, and normalized name.

**Complete TOOL Card List (30 cards):**
| ID | Title | Cost | Effect Summary |
|----|-------|------|----------------|
| edr-endpoint-detection-response | EDR -- Endpoint Detection & Response | 10 | Negiert den Effekt der nachsten BUG-Karte |
| siem-integration | SIEM Integration | 8 | Ziehe zusatzliche Karte aus Event/Glitch-Stapel, wahle aktive |
| honeypot-netzwerk | Honeypot Netzwerk | 12 | Reduziert APT-Punkte um 5, deckt aktuelle APT-Karte auf |
| threat-intel-feed | Threat Intel Feed | 15 | Verhindert eine APT Ziel-Karte |
| packet-capture-pcap | Packet Capture (PCAP) | 10 | Einmalig letzte APT-Aktion rekonstruieren und neutralisieren |
| memory-forensics-toolkit | Memory Forensics Toolkit | 15 | Deckt verdeckte Insider- oder APT-Karten auf |
| soar-plattform | SOAR Plattform | 20 | +5 Punkte und uberspringe einen negativen Eventeffekt |
| asset-inventory-scanner | Asset Inventory Scanner | 8 | Alle weiteren Event/Glitch-Karten kosten 1 Punkt weniger |
| patch-automation | Patch Automation | 12 | Entfernt 1 zufallige BUG-Karte dauerhaft aus dem Spiel |
| phishing-simulation-tool | Phishing Simulation Tool | 5 | APT verliert 3 Punkte fur nachsten Social-Engineering-Versuch |
| log-correlation-engine | Log Correlation Engine | 10 | Negiert nachsten APT-Angriff, der Logdaten betrifft |
| anomaly-detection-ai | Anomaly Detection AI | 18 | Deckt die nachsten zwei APT-Aktionen fruhzeitig auf |
| firewall-rule-optimizer | Firewall Rule Optimizer | 7 | Reduziert Schaden der nachsten Event/Glitch-Karte um 5 |
| account-lockdown-script | Account Lockdown Script | 12 | Verhindert eine kommende Insider/Bug-Karte vollstandig |
| dns-monitoring-suite | DNS Monitoring Suite | 9 | APT verliert 4 Punkte bei DNS-basierten Angriffen |
| email-threat-scanner | Email Threat Scanner | 6 | Verhindert die nachste Social-Engineering-Aktion |
| incident-response-playbooks | Incident Response Playbooks | 10 | +5 Punkte und ziehe zusatzliche Toolkarte |
| vulnerability-scanner | Vulnerability Scanner | 11 | Nachster APT-Angriff verursacht 50% weniger Schaden |
| log-normalizer | Log Normalizer | 6 | SOC erhalt 3 Punkte, kann Karte auf Ablagestapel ansehen |
| network-segmentation-manager | Network Segmentation Manager | 14 | APT verliert 5 Punkte bei lateral movement |
| bastion-host | Bastion Host | 12 | Negiert nachste APT-Zugriffsaktion |
| sysmon-deployment | Sysmon Deployment | 10 | Ziehe zusatzliche Karte aus Bug-Stapel |
| network-flow-analyzer | Network Flow Analyzer | 7 | SOC darf oberste Event-Karte ansehen |
| breach-detection-sensor | Breach Detection Sensor | 9 | Nachster Angriff verursacht keinen Punktverlust |
| kerberos-monitor | Kerberos Monitor | 8 | APT verliert 4 Punkte bei Angriffen auf Konten |
| password-auditor | Password Auditor | 6 | Entfernt 1 Social-Engineering-Event dauerhaft |
| api-security-gateway | API Security Gateway | 13 | Neutralisiert nachste APT-Tools-Karte |
| deception-engine | Deception Engine | 15 | SOC erhalt 5 Punkte, APT verliert 3 Punkte |
| backup-integrity-checker | Backup Integrity Checker | 8 | Verhindert APT-Karte, die Backup-Systeme betrifft |
| compliance-dashboard | Compliance Dashboard | 5 | SOC erhalt 3 Punkte, darf Tool-Karte austauschen |

### 4.5 EVENT (59 cards total: 19 negative + 40 positive)
Chaos cards that affect gameplay, often with dice-based outcomes. Negative events damage SOC; positive events grant SOC points.

**Mechanics:**
- Negative events (cost > 0): Base cost is applied as damage to SOC players
- Positive events (cost < 0): Base |cost| is granted as points to SOC players
- If the card has a `dice_effect`, a dice roll is triggered instead of immediate resolution
- Creates a PendingAction of type "dice_roll" that must be resolved

**Dice Resolution:**
- Roll 1d6 (values 1-6)
- Three outcome categories:
  - `on_1`: Effect when rolling a 1 (usually bad for SOC, e.g., "SOC -2 Punkte")
  - `on_normal`: Effect for rolls 2-5 (usually "Nichts" / nothing)
  - `on_6`: Effect when rolling a 6 (usually good, e.g., "Bonus +6 Punkte")

**Dice Effect Targeting:**
- "SOC -N Punkte" -> SOC loses N points
- "APT -N Punkte" -> APT loses N points
- "Bonus +N Punkte" -> Active player (who played the event) gains N points
- "Nichts" -> No effect

**Complete NEGATIVE EVENT Card List (19 cards, cost > 0 = SOC loses points):**
| ID | Title | Cost (SOC damage) | Footer | Dice |
|----|-------|-------------------|--------|------|
| event_mit_der_falschen_spur | Mit der falschen Spur | 4 | Ablenkung | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_kpi_terror | KPI Terror | 6 | Management-Druck | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_gebrauchtgeraete_falle | Gebraucht Gerate Falle | 8 | Hardware-Risiko | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_intranet_aktualisierung | Intranet Aktualisierung | 3 | Informationsverlust | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_falscher_alarm | Falscher Alarm | 2 | Fehlinterpretation | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_bug_in_ticket_system | Bug im Ticket System | 4 | Priorisierungsfehler | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_passwort_reset_chaos | Passwort Reset Chaos | 3 | Update-Fehler | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_monitoring_ausfall | Monitoring Ausfall | 8 | Blindflug | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_ausserplanmaessiges_audit | Ausserplanmassiges Audit | 4 | Audit-Druck | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_usb_stick_im_flur | USB-Stick im Flur | 6 | Social Engineering | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_fehlkonfigurierte_firewall | Fehlkonfig. Firewall | 8 | Konfigurationsfehler | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_patchday_verzoegerung | Patchday Verzogerung | 3 | Patchproblem | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_wechsel_des_ciso | Wechsel des CISO | 4 | Strategiewechsel | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_shadow_it | Shadow IT | 6 | Schatten-IT | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_dns_missconfiguration | DNS Fehlkonfiguration | 4 | DNS-Problem | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_phishing_welle | Phishing Welle | 8 | Phishing-Kampagne | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_verlorenes_notebook | Verlorenes Notebook | 6 | Geratemissbrauch | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_unerkannter_malwarefund | Unerkannter Malwarefund | 8 | Ubersehenes IOC | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_vpn_ausfall | VPN-Ausfall | 4 | Infrastrukturproblem | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |

**Complete POSITIVE EVENT Card List (40 cards, cost < 0 = SOC gains points):**
| ID | Title | SOC Gain | Footer | Dice |
|----|-------|----------|--------|------|
| event_positive_lucky_patchday | Glucklicher Patchday | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_user_reports_phishing | Aufmerksamer Mitarbeiter | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_early_ioc_detection | Fruher IOC-Fund | +4 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_successful_pentest | Erfolgreicher Pentest | +4 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_quick_ir_response | Schnelle IR-Reaktion | +5 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_clean_backup | Saubere Backups | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_user_awareness | Gute Security Awareness | +2 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_threat_hunting | Erfolgreiches Threat Hunting | +4 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_vendor_patch_hotfix | Schneller Hotfix vom Hersteller | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_blue_team_drill | Blue-Team Ubung | +4 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_ciso_support | Starker CISO-Support | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_board_budget_boost | Budget-Booster | +4 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_hw_upgrade | Hardware-Upgrade | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_log_source_added | Neue Logquelle integriert | +2 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_automation_workflow | Neuer Automations-Workflow | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_edr_rule_hit | Treffer im EDR | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_successful_containment | Erfolg bei der Eindammung | +4 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_cloud_hardening | Cloud Hardening | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_successful_tabletop | Tabletop Exercise Erfolg | +2 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_password_policy | Gute Passwort-Policy | +2 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_new_honeypot | Neuer Honeypot | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_noc_soc_collab | NOC/SOC Zusammenarbeit | +2 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_fast_patch_approval | Schnelle Patchfreigabe | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_devsecops_pipeline | DevSecOps Pipeline | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_config_baseline | Saubere Konfig-Baseline | +2 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_external_ioc_share | IOC-Sharing Community | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_noisy_attacker_spotted | Unvorsichtiger Angreifer | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_lucky_log_retention | Lange Logaufbewahrung | +2 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_ir_runbook_followed | IR-Runbook befolgt | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_network_visibility | Gute Netztransparenz | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_email_gateway_filter | Starker Mail-Filter | +2 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_endpoint_isolation | Schnelle Endpoint-Isolation | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_backup_network_segment | Abgetrenntes Backup-Netz | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_fast_comms | Klare Krisenkommunikation | +2 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_successful_recovery | Erfolgreiche Wiederherstellung | +4 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_policy_exception_denied | Abgelehnte Ausnahme | +2 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_clean_asset_inventory | Aktuelles Asset-Inventar | +3 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_fast_klassifizierung | Schnelle Ticket-Klassifizierung | +2 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_lucky_port_block | Glucklicher Port-Block | +2 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |
| event_positive_successful_deception | Gelungene Tauschung | +4 | Positives Ereignis | on_1: SOC -2, on_normal: Nichts, on_6: Bonus +6 |

### 4.6 MANAGEMENT (10 cards, cost 0)
Both sides can use these cards for disruption and cost manipulation.

**Mechanics:**
- All cost 0 to play (free cards)
- Effects are parsed from German card text:
  - "verdoppeln" -> CostMultiplier x2 (shop costs doubled for remainder of round)
  - "verdreifacht" -> CostMultiplier x3
  - "Runde aussetzen" -> SkipTurn (SOC skips their turn)
  - Point changes via text parsing
- Creates counter windows (SOC can counter with matching TOOL card)

**Complete MANAGEMENT Card List (10 cards):**
| ID | Title | Effect Summary | Counter (from footer) |
|----|-------|----------------|----------------------|
| mgmt_redteam | RedTeam | SOC skips turn (chaos and distraction) | Purple Team |
| mgmt_kpi_terror | KPI Terror | SOC skips turn (analyzing useless data) | Hinter dir, ein dreikopfiger Affe |
| mgmt_reorg | ReOrg | Cost multiplier x2 | Keine |
| mgmt_golfplatzaquise | Golfplatz Aquise | Cost multiplier x2 | Ich kummere mich drum |
| mgmt_budget_kuerzung | Budget Kurzung | Budget reduction (SOC must improvise) | Emergency-Fund (falls vorhanden) |
| mgmt_compliance_blitz | Compliance Blitz | SOC distraction (logs, reports, evidence) | Kein Backup, kein Mitleid |
| mgmt_lieferanten_review | Lieferanten Review | SOC time cost (meetings, forms, access reviews) | DevSecOP |
| mgmt_executive_training | Executive Training | Password chaos (people "forget" passwords) | Hinter dir, ein dreikopfiger Affe |
| mgmt_kuchenmeister | Der Kuchenmeister | Cost multiplier x2 (cake day distraction) | Ich kummere mich drum |
| mgmt_offsite | Offsite | Cost multiplier x3 (team offsite planning) | Ich kummere mich drum |

### 4.7 INSIDER (27 cards, cost 0)
Hidden trap cards for SOC players. Each SOC player receives 1 at game start, face down.

**Mechanics:**
- When played during ACTION phase:
  1. Card effects are applied (point changes, cost multipliers, skip turns)
  2. Player's `insider_triggered` flag is set to true
  3. Player's `switched_to_apt` flag is set to true
  4. Player's entire remaining hand is discarded
  5. Player now counts as APT for income, shop access, and win conditions
  6. Counter window is created (SOC can potentially block with matching TOOL)
- **Penalty for NOT playing**: At game end (round 8 or game over), SOC players who never triggered their insider lose points equal to the insider card's cost value

**Effect Types (parsed from German text):**
- "SOC verliert N Punkte" -> SOC loses points
- "APT erhalt +N Punkte" -> APT gains points
- "verdoppeln" -> Cost multiplier x2
- "Runde aussetzen" -> SOC skips turn

**Complete INSIDER Card List (27 cards):**
| ID | Title | Effect Summary | Counter (from footer) |
|----|-------|----------------|----------------------|
| insider_vergessenes_admin_konto | Vergessenes Admin Konto | SOC -5 Punkte, muss nachste Toolkarte abwerfen | EDR |
| insider_heimatfilme | Heimatfilme | Kosten der nachsten Karte verdoppelt | EDR |
| insider_kollege_oeffnet_mail | Kollege offnet verdachtige Mail | SOC -3 Punkte, APT +2 Punkte | Awareness |
| insider_shadow_it | Shadow IT Gerat | Deckt nachste APT-Karte auf | Inventory Scanner |
| insider_sharing_is_caring | Sharing is Caring | SOC -6 Punkte | Password Auditor |
| insider_fehlerhafte_firewall_regel | Fehlerhafte Firewall Regel | APT kann sofort zweite Karte spielen | Firewall Optimizer |
| insider_debug_port | Developer Debug Port offen | SOC -4 Punkte | Pentest |
| insider_mitarbeiter_nimmt_daten_mit | Mitarbeiter nimmt Daten mit | Ziehe eine weitere Insider/Bug-Karte | DLP |
| insider_abgelaufene_zertifikate | Abgelaufene Zertifikate | SOC -7 Punkte | Patch Automation |
| insider_everyone_rechte | Versehentlich gesetzte Everyone-Rechte | APT +4 Punkte | Access Review |
| insider_ungepatchtes_system | System bleibt ungepatcht | SOC -5 Punkte | Patch Automation |
| insider_smb1_aktiv | Altes SMB1 aktiviert | SOC -4 Punkte | Hardening Guide |
| insider_admin_vergisst_logout | Admin vergisst Logout | APT +3 Punkte | MFA Enforcement |
| insider_offenes_git_repo | Offenes Git Repository | SOC -5 Punkte | Secret Scanner |
| insider_toolbar_malware | Mitarbeiter installiert eigene Software | Ziehe zusatzliche Bug-Karte | Application Whitelisting |
| insider_unbekannte_admin_gruppe | Unbekannte Admin Gruppe | SOC -3 Punkte | AD Audit |
| insider_backup_job_fehler | Fehlkonfig. Backup-Job | Nachste APT Target wirkt doppelt | Backup Integrity Checker |
| insider_externer_zugriff_ohne_vpn | Externer Zugriff ohne VPN | SOC -6 Punkte | Zero Trust Gateway |
| insider_druckserver_kontrolle | Druckserver ausser Kontrolle | APT +3 Punkte | Network Segmentation |
| insider_datenbank_ohne_passwort | Datenbank ohne Passwort | SOC -7 Punkte | Credential Manager |
| insider_monitoring_falsch_konfiguriert | Monitoring falsch konfiguriert | Nachster Event/Glitch doppelt | SIEM Integration |
| insider_service_account_da | Service Account mit Domain Admin | APT +6 Punkte | Privilege Review |
| insider_ungetestete_aenderung | Ungetestete Anderung im Produktivsystem | SOC -5 Punkte | Change Management |
| insider_bitlocker_off | Festplatten Verschlusselung deaktiviert | Nachster Datenverlust-Event +5 Schaden | BitLocker Policy |
| insider_kein_virenscanner | Fehlender Virenscanner | SOC -3 Punkte | Endpoint Protection |
| insider_mfa_nur_fuer_manche | MFA nur fur manche | APT +4 Punkte | MFA Enforcement |
| insider_dns_rekonfiguration | DNS Rekonfiguration falsch | SOC -3 Punkte | DNS Monitoring |

---

## 5. Counter Window System

### How It Works
1. When APT_TOOLS, INSIDER, or MANAGEMENT cards are played, the system checks if the card's footer contains "Konter: [Name]"
2. If a counter name is found (and it's not "Keine"/none), a **counter window** of 15 seconds is created
   - During this window, SOC can play a matching TOOL card from their hand to negate the effect.
   - If countered: the original card's damage is reversed (SOC regains lost points), the counter card is removed from SOC's hand.
   - If the window expires without a counter, the effect stands.
3. **Important Exception (Instant Resolution)**:
   - If an APT_TOOL (specifically RECON, LATERAL, or IMPACT class) has NO counter listed (or "Keine"), it resolves **immediately**.
   - If the tool triggers a Target Stage Advancement (e.g., meeting stage requirements), the stage advances instantly without a counter window.
   - Example: *Log-Wiper Pro* (IMPACT tool) advances the stage from 2 to 3 instantly if unresolved.

### Counter Resolution
- SOC sends `counter` message with `card_instance_id` of the TOOL card to use
- System validates: card is in hand AND matches the required counter name
- If valid: pending action resolved, original damage reversed, counter stats incremented
- SOC can also send `decline_counter` to explicitly pass on the counter opportunity

---

## 6. Win Conditions

### APT Wins If:
1. **target_completed**: APT reaches the final required stage on their target card (highest non-optional stage, always stage 4)
2. **soc_points_zero**: ALL SOC players reach 0 or fewer points

### SOC Wins If:
1. **apt_points_zero**: APT reaches 0 or fewer points
2. **survived_all_rounds**: SOC survives all 8 rounds without APT winning (after cleanup of round 8)

### Simultaneous Zero Rule
If both APT and SOC hit 0 points on the same action, the **active player** (who just played the card) loses:
- APT plays a card and both hit 0 -> SOC wins (apt_points_zero)
- SOC plays a card and both hit 0 -> APT wins (soc_points_zero)

### End-of-Game Insider Penalties
At game end, before final win check:
- Each SOC player who DID NOT trigger their insider card loses points equal to the insider card's cost
- This can cause SOC to hit 0 and change the outcome

---

## 7. WebSocket Action Types (for recording)

These are the actions a player can take, sent as WebSocket messages:

| Action | Phase | Description |
|--------|-------|-------------|
| `choose_target` | SETUP | APT selects 1 of 2 drawn target cards |
| `advance_phase` | BUDGET/SHOP/ACTION | Move to the next phase |
| `buy_card` | SHOP | Buy a card from a category deck |
| `play_card` | ACTION | Play a card from hand |
| `advance_stage` | ACTION | APT advances to next target stage |
| `counter` | ACTION (during counter window) | SOC plays a counter card |
| `decline_counter` | ACTION (during counter window) | SOC passes on counter |
| `dice_roll` | ACTION (pending dice) | Resolve a dice roll |
| `discard` | CLEANUP | Discard cards to meet hand limit |

**Non-gameplay actions** (not recorded):
| Action | Description |
|--------|-------------|
| `ready` | Toggle ready state in lobby |
| `end_game` | Manually end the game |
| `pause` / `resume` | Pause/resume game |
| `cyrem_*` | CYREM training exercise actions |

---

## 8. Game State Structure

At any point, the game state consists of:

```
GameState:
  round_number: 1-8
  phase: SETUP | BUDGET | SHOP | ACTION | CLEANUP | GAME_OVER
  cost_multiplier: float (default 1.0, modified by MANAGEMENT cards)
  synergy_chain: list of tool_classes played this round [e.g., "RECON", "LATERAL"]
  apt_target_stage: 0-5 (current APT progress)
  apt_target_card_id: which target APT chose
  winner: null | "SOC" | "APT" | "NONE"
  win_reason: null | "target_completed" | "soc_points_zero" | "apt_points_zero" | "survived_all_rounds"

PlayerState (per player):
  points: integer (current balance)
  hand: list of card objects (private)
  played_cards: list of card objects (public, used for deck recycling)
  active_effects: list of active TOOL effects
  insider_card_id: hidden insider card (SOC only)
  insider_triggered: boolean
  switched_to_apt: boolean

Decks:
  category -> remaining card count
```

---

## 9. Strategic Concepts

### APT Strategy
- **Economy**: APT starts with only 10 points but earns 6/round. Must balance spending on APT_TOOLS with saving for expensive IMPACT cards
- **Synergy Chains**: Playing RECON -> LATERAL -> IMPACT tools in sequence grants +5 bonus. Plan tool plays to complete chains
- **Stage Advancement**: Higher stages unlock more powerful tools. Advance stages when beneficial, but each stage requires the previous required stage
- **Target Selection**: Higher points-per-stage targets (Sabotage ICS/OT: +8) are more rewarding but require expensive tools. Lower ones (Long Game: +3) offer consistent but smaller gains
- **Timing**: APT can skip optional stages (stages 2 and 5 on most targets). Going straight from stage 1 to stage 3 saves a turn

### SOC Strategy
- **Defense First**: DEFENSE cards are pure point gain (up to +13). Build a point buffer early
- **Counter Preparation**: Hold TOOL cards that match likely counter opportunities. Countering negates the full damage
- **Shop Economy**: SOC starts with 50 points. Buying cards costs 3-5 points each (modified by cost_multiplier). Budget carefully
- **Insider Risk**: Each SOC player has a hidden insider card. Triggering it switches you to APT. Not triggering it costs points at game end. Time it strategically
- **Survival**: If SOC survives 8 rounds, they win. Playing defensively (DEFENSE cards + counters) is a valid strategy
- **Positive Events**: With 40 positive EVENT cards in the deck, buying EVENTs has a good chance of granting SOC points rather than costing them

### Key Tensions
- APT must be aggressive enough to complete stages but not burn through points
- SOC must balance spending on tools (for defense) vs. saving points (survival)
- The insider mechanic creates trust issues -- any SOC player could betray
- Counter windows add real-time pressure -- SOC has 15 seconds to respond
- Cost multiplier from MANAGEMENT cards can cripple the shop phase for everyone
- EVENT cards are a gamble -- 40 out of 59 are positive for SOC, but negative events can be devastating

---

## 10. Recording Format

Each game is recorded as a `.jsonl` file with one JSON object per line:

**Line 1: Game Start Header**
```json
{"type": "game_start", "game_id": "uuid", "room_code": "ABC123", "player_ids": ["uuid1", "uuid2"], "timestamp": "ISO8601"}
```

**Lines 2-N: Action Records**
```json
{
  "game_id": "uuid",
  "turn_number": 1,
  "timestamp": "ISO8601",
  "player_id": "uuid",
  "player_role": "SOC|APT",
  "action_type": "play_card|buy_card|advance_phase|...",
  "action_data": {"card_instance_id": "...", "category": "..."},
  "state_before": {
    "round_number": 1,
    "phase": "SHOP",
    "cost_multiplier": 1.0,
    "synergy_chain": [],
    "apt_target_stage": 0,
    "apt_target_card_id": "apt_target_smash_and_grab",
    "players": [
      {
        "player_id": "uuid",
        "name": "Marco",
        "role": "SOC",
        "points": 50,
        "hand": [{"id": "...", "title": "...", "cost": 5, ...}],
        "played_cards": [],
        "active_effects": [],
        "insider_triggered": false,
        "switched_to_apt": false
      }
    ],
    "decks": {"APT_TARGETS": 6, "APT_TOOLS": 33, "DEFENSE": 15, ...}
  },
  "state_after": { ... },
  "result": {"card": {...}, "effects": [{"type": "soc_damage", "amount": 4}]},
  "metadata": {"room_code": "ABC123", "all_player_ids": ["uuid1", "uuid2"], "recording_version": "1.0"}
}
```

**Final Line: Game End Summary**
```json
{"type": "game_end", "game_id": "uuid", "total_turns": 42, "timestamp": "ISO8601"}
```

---

## 11. Effect Parser Reference

The game engine parses German card text into structured effects:

| German Text Pattern | Effect Type | Example |
|--------------------|-------------|---------|
| "SOC verliert N Punkte" | PointChange(SOC, -N) | "SOC-Team verliert 5 Punkte" |
| "SOC gewinnt N Punkte" | PointChange(SOC, +N) | "SOC-Team gewinnt 8 Punkte" |
| "APT erhalt +N Punkte" | PointChange(APT, +N) | "APT erhalt +3 Punkte" |
| "APT verliert N Punkte" | PointChange(APT, -N) | "APT verliert 5 Punkte" |
| "Reduziert APT-Punkte um N" | PointChange(APT, -N) | "Reduziert APT-Punkte um 4" |
| "verdoppeln/verdoppelt" | CostMultiplier(2.0) | "Kosten verdoppeln sich" |
| "Runde aussetzen" | SkipTurn(SOC) | "SOC muss eine Runde aussetzen" |
| "Ziehe eine Karte" | DrawCard(1) | "Ziehe eine zusatzliche Karte" |
| "Negiert" | NegateNext(type) | "Negiert die nachste BUG-Karte" |
| "Deckt ... auf" | RevealCard(APT) | "Deckt die nachste APT-Aktion auf" |

---

## 12. Card Count Summary

| Category | Total Cards | Notes |
|----------|-------------|-------|
| APT TARGETS | 8 | Win condition cards for APT |
| APT TOOLS | 39 | 10 RECON, 23 LATERAL, 6 IMPACT |
| DEFENSE | 17 | 9x +4pts, 4x +8pts, 3x +13pts |
| EVENT | 59 | 19 negative (cost SOC), 40 positive (grant SOC) |
| INSIDER | 27 | Each with unique counter requirement |
| TOOL | 30 | SOC utility/counter cards |
| MANAGEMENT | 10 | Free disruption cards |
| **Total** | **190** | |

---

## 13. Glossary

| Term | Meaning |
|------|---------|
| APT | Advanced Persistent Threat -- the attacker role |
| SOC | Security Operations Center -- the defender role |
| Stage | One of 6 steps (0-5) in APT's target objective |
| Synergy Chain | Sequence of RECON->LATERAL->IMPACT tool plays for bonus points |
| Counter Window | 15-second window for SOC to block an opponent's card effect |
| Insider | Hidden card that can switch a SOC player to APT side |
| Cost Multiplier | Modifier applied to all shop costs (default 1.0, can be doubled/tripled) |
| Hand Limit | Maximum 7 cards in hand, enforced during CLEANUP |
| Deck Recycling | When a shop deck is empty, played cards of that category are reshuffled back in |
| CYREM | Crisis Exercise Moderator -- optional observer role for training scenarios |
| Konter | German for "counter" -- the ability to block a card's effect |
| Punkte | German for "points" -- the primary resource and scoring mechanism |
