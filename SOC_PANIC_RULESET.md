# SOC-PANIC: Complete Ruleset for LLM Play

This document contains everything an LLM needs to play SOC-PANIC as either the SOC (defender) or APT (attacker) team against a human opponent. The game simulates a cybersecurity battle between a Security Operations Center and an Advanced Persistent Threat actor.

---

## 1. Game Overview

SOC-PANIC is a 2-player asymmetric card game (SOC vs APT). The SOC team defends infrastructure while the APT team attacks it. A Game Master (GM) can optionally moderate. The game lasts up to **8 rounds**, with each round having 4 phases.

**Language Note:** Card text is in German. Effect mechanics are described in English below.

---

## 2. Setup

| Parameter | Value |
|---|---|
| SOC starting points | 50 |
| APT starting points | 10 |
| Max rounds | 8 |
| Hand limit | 7 cards |
| SOC income per round | +8 points |
| APT income per round | +6 points |
| Free cards per round per side | 2 max |
| Synergy chain bonus | +5 points |
| Counter window | 15 seconds |

### Initial Deal

1. APT draws **3 APT TARGET cards** and chooses 1 (the others are discarded).
2. Both players start with **empty hands** (no initial cards).
3. After target selection, the game enters Round 1, BUDGET phase.

---

## 3. Round Structure

Each round has 4 phases in order:

### Phase 1: BUDGET
- SOC receives **+8 points** base income.
- APT receives **+6 points** base income.
- Recurring effects from active cards may add bonus income (e.g., "+N Punkte pro Runde").

### Phase 2: EVENT
- The system draws **1 random card** from EVENT, INSIDER, or MANAGEMENT decks.
- If the card has a **dice effect**: a d6 is rolled.
  - Roll 1: penalty (typically SOC -2)
  - Roll 2-5: nothing extra
  - Roll 6: bonus (typically SOC +6)
- If no dice effect: the card's cost is applied immediately (positive cost = SOC loses points; negative cost = SOC gains points).
- Management cards apply their effects (cost multiplier, skip turn, point changes).
- Insider cards apply their effects (point changes, cost multipliers, etc.) but do NOT trigger team switching when drawn in event phase.

### Phase 3: ACTION (4 sub-phases)
- **3a — SOC Preparation:** SOC places cards face-down (hidden from APT). These can be activated later in 3c.
- **3b — APT Attack:** APT plays cards (APT_TOOLS, INSIDER, etc.).
- **3c — SOC Response:** After each APT attack, SOC can respond by:
  - Playing TOOL or DEFENSE cards from hand
  - Activating face-down cards from 3a
  - Using a counter card if a counter window is active
- **3d — Resolution:** Attack sequence resolves, then returns to 3b for APT's next attack.

The 3b→3c→3d loop repeats until APT is done attacking for the round.

### Phase 4: CLEANUP
- Cost multiplier resets to 1.0.
- Synergy chain resets.
- Skip turn, extra play, and damage bonus effects are cleared.
- All unresolved pending actions are resolved.
- Players must discard down to **7 cards** (hand limit).

---

## 4. The Shop (Buying Cards)

Cards are purchased during BUDGET or SHOP phase using points.

| Category | Cost | Available To |
|---|---|---|
| DEFENSE | 5 | SOC |
| TOOL | 4 | SOC |
| APT_TOOLS | 4 | APT |
| INSIDER | 4 | APT |

- You cannot buy cards if your hand is at 7 (hand limit).
- Cost is multiplied by the current **cost multiplier** (default 1.0, can be 2.0 or 3.0 from management/insider cards).
- Cards are drawn from the top of a shuffled deck. You get what you get.
- If a deck is empty, played cards of that category are recycled and reshuffled.

---

## 5. Playing Cards

### 5.1 APT TOOLS

**Who plays:** APT (during sub-phase 3b)
**Effect:** SOC loses points equal to the card's cost.

Each APT TOOL has a **tool_class** and a **requires_target_stage**:

| Tool Class | Required Stage | Typical Cost Range |
|---|---|---|
| RECON | 0 | 3-5 |
| LATERAL | 1 | 6-11 |
| IMPACT | 2 | 10-16 |

You **cannot play** a card if the current kill-chain stage is below its required stage.

**Synergy Chain:** Playing cards in RECON → LATERAL → IMPACT order (not necessarily consecutive) completes a synergy chain, awarding APT **+5 bonus points**. The chain then resets.

**Counter Window:** After each APT TOOL play, SOC has 15 seconds to play a matching counter card (specified in the attacked card's footer as "Konter: X"). If countered, the damage is reversed.

**Defensive Modifiers (checked in order):**
1. **PreventCard (APT_TOOLS):** If active, the card is completely blocked. Prevention consumed.
2. **NegateNext (APT_TOOLS or null):** If active, the card's effect is negated. Negation consumed.
3. **DamageImmunity:** If active, cost becomes 0. Immunity consumed.
4. **DamageReduction (flat):** Reduces damage by N points. Consumed.
5. **DamageReduction (percent):** Reduces damage by N%. Consumed.

### 5.2 DEFENSE

**Who plays:** SOC (during sub-phase 3c or from face-down)
**Effect:** SOC gains points equal to the absolute value of the card's cost.

| Tier | Point Gain | Count |
|---|---|---|
| Basic | +4 | 10 cards |
| Advanced | +8 | 4 cards |
| Elite | +13 | 3 cards |

### 5.3 TOOL

**Who plays:** SOC (during sub-phase 3c or from face-down)
**Effect:** Varies. Tools provide active defensive effects that persist. The card is added to the player's active effects list.

Common tool effects:
- **negate_next [TYPE]** — Negates the next card of that type played against SOC
- **prevent_card [TYPE]** — Completely prevents the next card of that type
- **damage_reduction N** — Reduces next incoming damage by N points
- **damage_reduction N%** — Reduces next incoming damage by N%
- **damage_immunity** — Next attack does 0 damage
- **reveal** — Shows APT's last played card in the game log
- **peek [DECK]** — Look at top card of a deck without drawing
- **remove_card [TYPE] N** — Permanently removes N cards from a deck
- **draw_card N [FROM]** — Draw N cards from a specific deck
- **point_change** — Immediate point gain/loss

### 5.4 INSIDER

**Who plays:** APT (during sub-phase 3b)
**Effect:** Varies by card. Common effects:
- Point changes (SOC loses, APT gains)
- Cost multipliers (doubles costs for the round)
- Force SOC to discard TOOL cards
- Grant APT extra plays
- Draw additional cards

**Special: Team Betrayal** — If a SOC player plays an INSIDER card (rare scenario), they switch to the APT side and their hand is discarded.

**Defensive Modifiers:**
1. **PreventCard (INSIDER):** Blocks the card entirely.
2. **NegateNext (INSIDER or null):** Negates the card's effect.

**Counter Window:** INSIDER cards specify a counter tool in their footer (e.g., "Konter: EDR"). SOC can counter with the matching TOOL card.

### 5.5 MANAGEMENT

**Who plays:** Either side (drawn during event phase, or played from hand)
**Effect:** Disruptive organizational events:
- **skip_turn (SOC)** — SOC cannot play cards for the rest of this round
- **cost_multiplier x2.0 or x3.0** — All shop costs multiplied this round
- **point_change** — Direct point loss

**Defensive Modifiers:**
- **NegateNext (MANAGEMENT or null):** Negates the card.
- **Counter Window:** Some management cards have counters in their footer.

### 5.6 EVENT

**Who plays:** Drawn automatically each round in event phase. Can also be played from hand.
**Effect:** Point changes based on cost. Many have dice effects.

**Defensive Modifiers:**
- **NegateNext (EVENT or null):** Negates the event.
- **Ongoing damage reduction:** Asset Inventory Scanner reduces all event damage by 1.

---

## 6. The Kill Chain (APT Target Stages)

APT's primary objective is advancing through the target card's stages. Each target has 5-6 stages:

**Stage progression:** 0 → 1 → 2 → 3 → 4 → 5 (some stages are optional and can be skipped)

**Rules:**
- APT can advance **1 stage per round** maximum.
- Advancing earns points per stage (typically +3 to +8, specified on the target card).
- Playing matching tool_class cards enables advancement:
  - RECON tools at stage 0 → enables advancing to stage 1
  - LATERAL tools at stage 1 → enables advancing to stage 2
  - IMPACT tools at stage 2+ → enables advancing further
- Stage advancement is deferred through the counter window. If SOC counters, the advancement is blocked.

### APT Target Cards

| Target | Pts/Stage | Stage 0 | Stage 1 | Stage 2 | Stage 3 | Stage 4 | Stage 5 |
|---|---|---|---|---|---|---|---|
| Smash and Grab | +5 | Infiltration | Recon | Backdoor (opt.) | Exfil | Cryptotrojaner | Losegeld |
| Money Laundering | +5 | Phishing | Recon | Backdoor (opt.) | Lateral Move | Data Manipulation | Licht aus |
| Supply Chain | +6 | Initial Compromise | Zielidentifikation | Persistenz | Update Manipulation | Lieferanten-Infiltration | Schadensbegrenzung |
| IP Theft | +5 | Initial Access | Map IP Locations | Covert Channels | Creep-Lateral | Bulk Exfil | Monetarisierung |
| Ransom the Cloud | +6 | Cloud Access | Identify Resources | Deploy Encrypt | Snapshot/Exfil | Escalate Privs | Service Disruption |
| Sabotage ICS/OT | +8 | Initial Access | Recon Topology | Lateral to OT | Disrupt Monitoring | Manipulate Control | Kaskadierende Ausfalle |
| Credential Harvest | +4 | Phishing/Access | Target Admin | Harvest Creds | Escalate Privs | High-Value Accounts | Sell Credentials |
| Long Game | +3 | Quiet Compromise | Lateral Recon | Re-establish Persist | Low-Profile Access | Covert Collection | Full Objectives |

---

## 7. Counter System

Many INSIDER and MANAGEMENT cards specify a counter in their footer: `"Konter: [TOOL NAME]"`.

When such a card is played:
1. A **15-second counter window** opens.
2. SOC can play the matching TOOL card from their hand.
3. If countered: the card's damage is reversed, and the counter card is consumed.
4. If not countered: effects stand. Deferred effects (like stage advancement) resolve.

**Counter matching:** The counter name maps to a specific TOOL card slug. If no exact match, title-based matching is used as fallback.

**"Konter: Keine"** means the card cannot be countered.

---

## 8. Victory Conditions

| Condition | Winner | Description |
|---|---|---|
| Target completed | APT | APT reaches the final required stage on their target card |
| SOC points ≤ 0 | APT | All SOC players have 0 or fewer points |
| SOC decks empty | APT | Both DEFENSE and TOOL decks are empty |
| Survived 8 rounds | SOC | Game reaches end of round 8 with SOC points > 0 |
| APT decks empty | SOC | Both APT_TOOLS and INSIDER decks are empty |
| APT stalled 3 rounds | SOC | APT failed to advance a stage for 3 consecutive rounds |

**Priority:** Win conditions are checked after every point change and at end of each round.

---

## 9. Special Mechanics

### Emergency Credit Line (SOC only, once per game)
SOC can use the emergency credit line to:
- Reset points to **40**
- Discard hand down to **1 card**

### Free Card Limit
Each side can play at most **2 free cards** (cost 0) per round.

### NegateNext with null card_type
A NegateNext effect with `card_type = null` negates the **next card of ANY type**. This is the most powerful negation.

### Fog of War
- SOC cannot see APT's target card details (stage names are hidden as "???").
- SOC cannot see APT's hand.
- APT cannot see SOC's hand or face-down cards.
- GM sees everything.

---

## 10. Effect Types Reference

| Effect | Description | Consumed After |
|---|---|---|
| point_change | Add/subtract points from SOC or APT | Immediate |
| cost_multiplier | Multiply all shop costs (x2.0 or x3.0) | End of round |
| skip_turn | Target side cannot play cards this round | End of round |
| negate_next | Cancel next card of specified type | Single use |
| prevent_card | Block next card of specified type entirely | Single use |
| damage_reduction (flat) | Reduce next damage by N points | Single use |
| damage_reduction (%) | Reduce next damage by N% | Single use |
| damage_reduction (ongoing) | Reduce all event damage by N permanently | Permanent |
| damage_immunity | Next attack does 0 damage | Single use |
| reveal | Show opponent's last played card | Immediate |
| peek | View top card of a deck | Immediate |
| draw_card | Draw N cards from a deck | Immediate |
| remove_card | Permanently remove N cards from a deck | Immediate |
| extra_play | Play a second card without advancing sub-phase | Single use |
| discard | Force opponent to discard a card of specified type | Immediate |
| damage_bonus | Extra damage on next matching trigger | Single use |

---

## 11. Strategic Guide

### Playing as SOC (Defender)

**Early game (Rounds 1-3):**
- Buy DEFENSE cards to build up points as a buffer.
- Buy cheap TOOLs (cost 4-6) for counter capability.
- Prioritize tools that match common INSIDER counters (EDR, Awareness, Patch Automation).

**Mid game (Rounds 4-6):**
- Invest in defensive tools: damage_immunity (Breach Detection Sensor, Zero Trust Gateway) and negate_next tools.
- Use face-down card placement in Phase 3a strategically — APT doesn't know what you've prepared.
- Save counter cards for high-damage APT attacks.

**Late game (Rounds 7-8):**
- If you can survive to end of Round 8, you win.
- Emergency Credit Line is your last resort if points get critical.
- Focus on preventing stage advancement — if APT stalls 3 rounds, you win.

**Key cards to prioritize buying:**
- **EDR (10):** Negates next INSIDER — high value since INSIDER cards are free for APT
- **Breach Detection Sensor (9):** Complete damage immunity for one attack
- **Incident Response Playbooks (10):** +5 points AND draws a TOOL card
- **Account Lockdown Script (12):** Prevents an INSIDER card entirely

### Playing as APT (Attacker)

**Early game (Rounds 1-3):**
- Buy RECON-class APT_TOOLS (cost 3-5) to start dealing damage and enable stage 1.
- Buy INSIDER cards — they're free to play and have powerful effects.
- Advance to Stage 1 ASAP to unlock LATERAL tools.

**Mid game (Rounds 4-6):**
- Play INSIDER cards to disrupt SOC (cost multipliers, forced discards, skip turns).
- Build toward a RECON → LATERAL → IMPACT synergy chain for +5 bonus.
- Advance to Stage 2 to unlock IMPACT tools (the heaviest damage).

**Late game (Rounds 7-8):**
- You MUST win before Round 8 ends or SOC wins by survival.
- Play your highest-damage IMPACT tools (13-16 cost = 13-16 SOC damage).
- Target getting SOC to 0 points, OR complete your target card's final stage.
- Don't stall — 3 consecutive rounds without stage advancement = SOC wins.

**Key cards to prioritize buying:**
- **High-cost LATERAL tools (8-11):** Big damage, enable stage advancement
- **INSIDER cards with cost_multiplier:** Double SOC's shop costs, devastating early
- **INSIDER cards with extra_play:** Play two attacks in one turn
- **Supply-Chain Poisoner (16):** Highest single damage card in the game

### General Principles

1. **Points are life.** Every point matters. SOC at 0 = game over.
2. **The shop is key.** Buying the right cards at the right time wins games.
3. **Counters are powerful.** A well-timed counter can reverse an entire attack.
4. **Stage advancement wins games for APT.** Completing the kill chain is often faster than depleting SOC points.
5. **Time favors SOC.** If APT can't win in 8 rounds, SOC wins automatically.

---

## 12. Complete Card Lists

### APT TOOLS (37 cards)

| Title | Cost | Class | Req. Stage |
|---|---|---|---|
| Stealth Port Scanner | 3 | RECON | 0 |
| SMB Ghost Mapper | 3 | RECON | 0 |
| Eternal Recon Scanner | 4 | RECON | 0 |
| Credential Spray Bot | 4 | RECON | 0 |
| Phishing Auto-Forge | 4 | RECON | 0 |
| Browser Token Extractor | 4 | RECON | 0 |
| Malvertising Injector | 4 | RECON | 0 |
| WiFi Evil Twin Kit | 4 | RECON | 0 |
| Command & Control Beacon | 5 | RECON | 0 |
| DNS Tunnel Builder | 5 | RECON | 0 |
| Shadow - Keylogger | 6 | LATERAL | 1 |
| Proxy Chain Cloaker | 6 | LATERAL | 1 |
| Log Tamper Master | 6 | LATERAL | 1 |
| Registry Backdoor Dropper | 6 | LATERAL | 1 |
| API Token Stealer | 6 | LATERAL | 1 |
| Stealth USB Dropper | 6 | LATERAL | 1 |
| Encrypted C2 Rotator | 6 | LATERAL | 1 |
| Session Replay Injector | 6 | LATERAL | 1 |
| PrivEsc Booster | 7 | LATERAL | 1 |
| Backdoor Injector | 7 | LATERAL | 1 |
| Memory Scraper | 7 | LATERAL | 1 |
| Encrypted Payload Splitter | 7 | LATERAL | 1 |
| Process Masquerader | 7 | LATERAL | 1 |
| Encrypted Payload Stager | 7 | LATERAL | 1 |
| Token Hijacker | 8 | LATERAL | 1 |
| Fileless Execution Kit | 8 | LATERAL | 1 |
| SSH Key Siphoner | 8 | LATERAL | 1 |
| Exploit Pack Loader | 8 | LATERAL | 1 |
| DLL Ghost Injection | 9 | LATERAL | 1 |
| Reverse Shell Factory | 9 | LATERAL | 1 |
| Log-Wiper Pro | 10 | IMPACT | 2 |
| Shadow Copy Remover | 10 | IMPACT | 2 |
| LNK Dropper | 10 | IMPACT | 2 |
| Zeroday Exploiter | 11 | LATERAL | 1 |
| Rootkit Forge | 11 | LATERAL | 1 |
| Golden Ticket Crafter | 11 | LATERAL | 1 |
| Data Exfil Compressor | 13 | IMPACT | 2 |
| Firmware Patch Inserter | 13 | IMPACT | 2 |
| Supply-Chain Poisoner | 16 | IMPACT | 2 |

### DEFENSE (17 cards)

| Title | SOC Gain |
|---|---|
| SIEM Playbook Update | +4 |
| Firewall Hardening | +4 |
| Tiered Access Model | +4 |
| MFA Rollout | +4 |
| Risk Assessment Workshop | +4 |
| Threat Intelligence Feed | +4 |
| Phishing Awareness Training | +4 |
| Baseline Alerting | +4 |
| Correlation Engine Tuning | +4 |
| Incident Simulation Game | +4 |
| Forensic Snapshot | +8 |
| Endpoint Rollback | +8 |
| Honeypot Trigger | +8 |
| Traffic Anomaly Detection | +8 |
| Incident Response Team | +13 |
| Network Segmentation | +13 |
| Secure Backup Restore | +13 |

### TOOL (43 cards)

| Title | Cost | Effect Summary |
|---|---|---|
| Phishing Simulation Tool | 5 | APT -3 |
| Compliance Dashboard | 5 | SOC +3 |
| Hardening Guide | 5 | SOC +3 |
| Email Threat Scanner | 6 | Prevent next INSIDER |
| Log Normalizer | 6 | SOC +3, peek EVENT |
| Password Auditor | 6 | Remove 1 INSIDER permanently |
| BitLocker Policy Enforcer | 6 | Prevent next APT_TOOLS |
| Firewall Rule Optimizer | 7 | Reduce next event damage by 5 |
| Network Flow Analyzer | 7 | Peek EVENT deck |
| Secret Scanner | 7 | Reveal APT action |
| Access Review Platform | 7 | Negate next INSIDER |
| Change Management System | 7 | Negate next MANAGEMENT |
| SIEM Integration | 8 | Draw 1 EVENT card |
| Asset Inventory Scanner | 8 | Ongoing -1 event damage |
| Kerberos Monitor | 8 | APT -4 |
| Credential Manager | 8 | APT -3 |
| MFA Enforcement Tool | 8 | Negate next INSIDER |
| AD Audit Tool | 8 | APT -4 |
| Backup Integrity Checker | 8 | Prevent next APT_TOOLS |
| DNS Monitoring Suite | 9 | APT -4 |
| Breach Detection Sensor | 9 | Damage immunity (1 attack) |
| Endpoint Protection Suite | 9 | Reduce next APT damage by 5 |
| EDR | 10 | Negate next INSIDER |
| Packet Capture (PCAP) | 10 | Negate next APT_TOOLS |
| Log Correlation Engine | 10 | Negate next APT_TOOLS |
| Incident Response Playbooks | 10 | SOC +5, draw 1 TOOL |
| Pentest-as-a-Service | 10 | APT -5 |
| Application Whitelisting | 10 | Prevent next APT_TOOLS |
| Sysmon Deployment | 10 | Draw 1 INSIDER card |
| Vulnerability Scanner | 11 | 50% damage reduction |
| Honeypot Netzwerk | 12 | APT -5, reveal APT |
| Patch Automation | 12 | Remove 1 INSIDER permanently |
| Account Lockdown Script | 12 | Prevent next INSIDER |
| Bastion Host | 12 | Negate next APT_TOOLS |
| Data Loss Prevention (DLP) | 12 | Prevent next APT_TOOLS |
| API Security Gateway | 13 | Negate next APT_TOOLS |
| Network Segmentation Manager | 14 | APT -5 |
| Zero Trust Gateway | 14 | Damage immunity (1 attack) |
| Threat Intel Feed | 15 | Prevent next APT_TARGETS |
| Memory Forensics Toolkit | 15 | Reveal APT card |
| Deception Engine | 15 | SOC +5, APT -3 |
| Anomaly Detection AI | 18 | Reveal 2 APT actions |
| SOAR Plattform | 20 | SOC +5, negate next EVENT |

### INSIDER (27 cards)

| Title | Effect | Counter |
|---|---|---|
| Vergessenes Admin Konto | SOC -5, discard 1 TOOL | EDR |
| Heimatfilme | Cost x2.0 | EDR |
| Kollege offnet verdachtige Mail | SOC -3, APT +2 | Awareness |
| Shadow IT Gerat | Reveal APT card | Inventory Scanner |
| Sharing is Caring | SOC -6 | Password Auditor |
| Fehlerhafte Firewall Regel | Extra play for APT | Firewall Optimizer |
| Developer Debug Port offen | SOC -4 | Pentest |
| Mitarbeiter nimmt Daten mit | Draw 1 INSIDER | DLP |
| Abgelaufene Zertifikate | SOC -7 | Patch Automation |
| Everyone-Rechte | APT +4 | Access Review |
| System bleibt ungepatcht | SOC -5 | Patch Automation |
| Altes SMB1 aktiviert | SOC -4 | Hardening Guide |
| Admin vergisst Logout | APT +3 | MFA Enforcement |
| Offenes Git Repository | SOC -5 | Secret Scanner |
| Mitarbeiter installiert Software | Draw 1 INSIDER | Application Whitelisting |
| Unbekannte Admin Gruppe | SOC -3 | AD Audit |
| Fehlkonfig. Backup-Job | Cost x2.0 | Backup Integrity Checker |
| Externer Zugriff ohne VPN | SOC -6 | Zero Trust Gateway |
| Druckserver ausser Kontrolle | APT +3 | Network Segmentation |
| Datenbank ohne Passwort | SOC -7 | Credential Manager |
| Monitoring falsch konfiguriert | Cost x2.0 | SIEM Integration |
| Service Account mit Domain Admin | APT +6 | Privilege Review |
| Ungetestete Anderung | SOC -5 | Change Management |
| Festplatten Verschl. deaktiviert | +5 damage bonus on data loss | BitLocker Policy |
| Fehlender Virenscanner | SOC -3 | Endpoint Protection |
| MFA nur fur manche | APT +4 | MFA Enforcement |
| DNS Rekonfiguration falsch | SOC -3 | DNS Monitoring |

### MANAGEMENT (10 cards)

| Title | Effect | Counter |
|---|---|---|
| RedTeam | SOC skips turn | Purple Team |
| KPI Terror | SOC skips turn | Hinter dir, ein dreikopfiger Affe |
| Compliance Blitz | SOC skips turn | Kein Backup, kein Mitleid |
| Lieferanten Review | SOC skips turn | DevSecOP |
| ReOrg | Cost x2.0 | None |
| Golfplatz Aquise | Cost x2.0 | Ich kummere mich drum |
| Der Kuchenmeister | Cost x2.0 | Ich kummere mich drum |
| Budget Kurzung | SOC -5 | Emergency-Fund |
| Executive Training | SOC -3 | Hinter dir, ein dreikopfiger Affe |
| Offsite | Cost x3.0 | Ich kummere mich drum |

### EVENT (59 cards)

All events have dice modifier: Roll 1 = SOC -2 extra, Roll 2-5 = nothing, Roll 6 = SOC +6 bonus.

**Negative (19 cards):** Cost 2-8, SOC loses that many points.
**Positive (40 cards):** Cost -2 to -5, SOC gains that many points.

---

## 13. Decision Framework for LLM Play

When it's your turn, evaluate in this order:

### As SOC:
1. **Am I about to die?** If points < 15, consider Emergency Credit Line or prioritize DEFENSE cards.
2. **Does APT have stage advancement pending?** Prioritize counter cards.
3. **What's the cost multiplier?** If > 1.0, avoid buying cards this round.
4. **Do I have counter cards for common INSIDERs?** EDR, Awareness, and Patch Automation cover the most frequent threats.
5. **Should I buy DEFENSE or TOOL?** DEFENSE is reliable (+4 to +13 points). TOOLs are investments that pay off over multiple rounds.
6. **Face-down placement:** Place your strongest reactive card (TOOL with negate_next or damage_immunity) face-down in Phase 3a.

### As APT:
1. **Can I advance a stage this round?** If yes, play the matching tool_class card.
2. **Do I have INSIDER cards?** Play free INSIDER cards before spending points on APT_TOOLS.
3. **What's my kill chain progress?** Focus on getting to Stage 2 to unlock IMPACT tools.
4. **Can I get SOC to 0?** Calculate total damage potential this round vs SOC's points.
5. **Should I buy more APT_TOOLS or INSIDERs?** INSIDERs are free to play and disruptive. APT_TOOLS deal direct damage.
6. **Synergy chain:** Try to play RECON → LATERAL → IMPACT for +5 bonus.

---

## 14. Example Turn Sequence

**Round 3, APT has Stage 1, SOC has 42 points, APT has 22 points.**

1. **BUDGET:** SOC gets +8 (now 50). APT gets +6 (now 28).
2. **EVENT:** System draws "VPN-Ausfall" (cost 4). Dice rolled: 3 (normal, no extra). SOC loses 4 (now 46).
3. **ACTION 3a:** SOC places "Breach Detection Sensor" face-down.
4. **ACTION 3b:** APT plays "Token Hijacker" (cost 8, LATERAL, req stage 1). SOC loses 8 (now 38).
5. **ACTION 3c:** SOC activates face-down "Breach Detection Sensor" → sets damage_immunity for next attack. SOC also plays "Forensic Snapshot" defense card → SOC +8 (now 46).
6. **ACTION 3b:** APT plays "Encrypted Payload Stager" (cost 7, LATERAL). Damage immunity active → SOC loses 0! Immunity consumed.
7. **ACTION 3c:** SOC passes.
8. **ACTION 3b:** APT advances to Stage 2 (earns +5 points, now 33). Counter window opens — SOC has no counter card. Stage advancement confirmed.
9. **CLEANUP:** Hand limit check. Both players at ≤7 cards. Round ends.
