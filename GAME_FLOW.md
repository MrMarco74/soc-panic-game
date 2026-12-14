# SOC-PANIC: Game & Turn Flow

> Auto-generated from the game-backend source code. This document describes the
> actual implemented mechanics, not design intent.

---

## 1. Overview

SOC-PANIC is an asymmetric cybersecurity card game:

- **1 APT player** (attacker) vs **1–4 SOC players** (defenders)
- Up to **8 rounds** (72-minute max gameplay)
- Optional observer roles: GM, CYREM (crisis exercise moderator), Spectator

---

## 2. Starting State

| Role | Starting Points | Income / Round | Initial Cards |
|------|-----------------|----------------|---------------|
| APT  | 20              | +6             | 5 APT_TOOLS   |
| SOC  | 50 each         | +8             | 3 TOOL (SOC Lead), 1 hidden INSIDER each |

### Setup Sequence (`SETUP` phase)

1. Shuffled decks are created for all 7 card categories.
2. APT draws 2 `APT_TARGET` cards and selects 1 (stored as `apt_target_card_id`, stage 0).
3. APT draws 5 `APT_TOOLS` into hand.
4. SOC Lead draws 3 `TOOL` cards.
5. Each SOC player receives 1 hidden `INSIDER` card (`insider_card_id`).
6. Phase transitions to `BUDGET`; all `phase_ready` flags are reset.

---

## 3. Round Structure

Each round cycles through four phases in order:

```
BUDGET → EVENT → ACTION → CLEANUP
```

After `CLEANUP`, win conditions are checked. If no winner and round < 8, a new
round starts at `BUDGET`.

---

### Phase 1: BUDGET

**Purpose**: Distribute income.

1. All active players receive income:
   - SOC: **+8 points** each
   - APT: **+6 points**
   - Switched SOC (insider traitors): **+6 points** (APT income rate)
2. Per-round counters reset: `stage_advanced_this_round = false`,
   `free_cards_played_soc = 0`, `free_cards_played_apt = 0`.
3. Players may buy cards from the shop. Purchases cost points
   (DEFENSE 10, TOOL 15, MANAGEMENT 20, APT_TOOLS 10, INSIDER 20, each
   multiplied by `cost_multiplier`). Two limits apply to everyone, human and
   bot alike: a hand limit of 7 cards and at most
   `Config::MAX_BUYS_PER_ROUND` (3) purchases per round.
   - SOC can buy: `DEFENSE`, `TOOL`
   - APT can buy: `APT_TOOLS`, `INSIDER`

**Advancement**: All SOC + APT players must call `advance_phase()` (lock-step).

---

### Phase 2: EVENT

**Purpose**: Draw and resolve a random event card.

1. A random category is selected from `EVENT`, `INSIDER`, or `MANAGEMENT`.
2. The top card is drawn from that deck (if empty, played cards are recycled in).
3. If the card has a `dice_effect`:
   - A `PendingAction(type="dice_roll")` is created.
   - A player rolls 1d6; outcomes are looked up:
     - **1**: `on_1` effect (typically SOC loses points)
     - **2–5**: `on_normal` effect (typically nothing)
     - **6**: `on_6` effect (typically bonus points for roller)
4. If no `dice_effect`: card effects are applied immediately (point changes,
   cost multipliers, skip turns, draw cards).

**Advancement**: All SOC + APT players must call `advance_phase()` (lock-step).

---

### Phase 3: ACTION (Turn-Based Sub-Phases)

The most complex phase. It has three sub-phases that loop:

#### Sub-Phase 3a — SOC Pre-Action (face-down preparation)

- **Who acts**: SOC players only.
- SOC places `TOOL` or `DEFENSE` cards **face-down** via `play_card_facedown()`.
- Cost is paid immediately (subject to `cost_multiplier`).
- Max 2 free (cost-0) cards per side per round.
- **Advancement**: All SOC players call `advance_phase()` → transition to **3b**.

#### Sub-Phase 3b — APT Attack

- **Who acts**: APT player only.
- APT plays an `APT_TOOLS` card via `play_card()`.
- **Face-down check**: If SOC has face-down cards, the first one is auto-revealed
  and both cards are discarded — the attack is negated. Loop stays in 3b.
- **No face-down cards**: The attack resolves normally:
  1. All SOC players lose points equal to the tool's cost (modified by defenses
     and `cost_multiplier`).
  2. A **counter window** opens (15 seconds) if the card's footer specifies a
     counter name (not "Keine").
  3. Stage advancement is **deferred** until the counter window closes.
  4. Transition to **3c**.
- **Exiting**: APT calls `advance_phase()` while no attack is pending →
  transition to `CLEANUP`.

#### Sub-Phase 3c — SOC Response

- **Who acts**: SOC players only.
- SOC may:
  - `activate_facedown_card()` — reveal a prepared defense.
  - `attempt_counter()` — play a matching `TOOL` card from hand to negate the
    attack (damage is reversed, stage advancement is cancelled).
  - `decline_counter()` — accept the damage.
- Counter window auto-resolves after 15 seconds if no action is taken.
- **Advancement**: All SOC players call `advance_phase()` → resolve the attack,
  transition back to **3b**.

#### The 3b ↔ 3c Loop

```
3a (SOC prep)
 └─→ 3b (APT plays tool)
      ├─ face-down negates → stay in 3b
      └─ attack resolves → 3c (SOC responds)
                            └─→ 3b (next APT attack)
                                 └─ APT signals ready → CLEANUP
```

The loop continues until the APT player explicitly calls `advance_phase()` in 3b.

---

### Phase 4: CLEANUP

**Purpose**: Reset round state and enforce hand limits.

1. `cost_multiplier` resets to 1.0.
2. `synergy_chain` is cleared.
3. Round-scoped effects are removed (skip_turn, extra_play, damage_bonus, etc.).
4. Unresolved pending actions are auto-resolved.
5. **Hand limit enforced**: Players with > 7 cards must discard down to 7 before
   they can call `advance_phase()`.
6. `current_event_card` is cleared from stats.

**Advancement**: All SOC + APT players must call `advance_phase()` (lock-step).

---

## 4. Win Conditions

### APT Wins If

| Condition | Description |
|-----------|-------------|
| `target_completed` | APT reaches the final required stage of their target (stage 4) |
| `soc_points_zero` | All SOC players reach ≤ 0 points |
| `soc_decks_empty` | Both `DEFENSE` and `TOOL` decks are empty |

### SOC Wins If

| Condition | Description |
|-----------|-------------|
| `apt_points_zero` | APT reaches ≤ 0 points |
| `apt_decks_empty` | Both `APT_TOOLS` and `INSIDER` decks are empty |
| `apt_stalled` | APT doesn't advance a stage for 3 consecutive rounds |
| `survived_all_rounds` | SOC survives all 8 rounds |

### Simultaneous Zero Rule

If both sides hit 0 on the same action, the **active player** (who just played
the card) loses.

### End-of-Game Insider Penalty

At round 8, before the final win check: each SOC player who never triggered
their insider card loses points equal to that card's cost. This can flip the
outcome.

---

## 5. Card Categories

### APT TARGETS (8 cards)

Define the APT's win objective. Each target has 6 stages (0–5), with stages 0–3
required and 4–5 optional (varies by card). The final required stage is always 4.
Advancing a stage grants `points_per_stage × new_stage_number` bonus points.

### APT_TOOLS (39 cards)

APT attack cards. Cost range: 3–16 points (damage dealt to all SOC players).

Each tool has a `tool_class` that determines when it can be played and how it
advances the APT kill chain:

| Class    | Count | Stage Req. | Advances To |
|----------|-------|------------|-------------|
| RECON    | 10    | Stage 0+   | Stage 1     |
| LATERAL  | 23    | Stage 1+   | Stage 2     |
| IMPACT   | 6     | Stage 2+   | Stage + 1   |

**Synergy chain**: Playing RECON → LATERAL → IMPACT (in order, not necessarily
consecutive) grants APT **+15 bonus points**. The chain resets after completion
or at CLEANUP.

### DEFENSE (17 cards)

SOC point-gain cards. Cost range: −4 to −13 (negative cost = points gained).
No counter window, no special effects.

### TOOL (30 cards)

SOC utility cards with persistent effects. Cost range: 5–20 points. When played,
added to `active_effects[]`. Used for countering APT attacks during counter
windows (slug must match the counter requirement).

Parsed effects include: point changes, negate next card, draw cards, reveal
opponent cards, damage reduction (flat or %), damage immunity, prevent card type,
peek at deck, remove cards from deck.

### EVENT (59 cards: 19 negative, 40 positive)

Random event cards drawn during the EVENT phase. Negative events deal damage to
SOC; positive events grant points. Many have dice effects (roll 1d6 for outcome).

### MANAGEMENT (10 cards)

Disruption cards (cost: 0). Effects include cost multipliers (`×2` or `×3`),
skip turns, and point changes. Can create counter windows.

### INSIDER (27 cards)

Hidden betrayal cards. Each SOC player gets 1 at game start. When a SOC player
plays their insider:

1. Card effects are applied (point changes, cost multipliers, etc.).
2. `insider_triggered = true`, `switched_to_apt = true`.
3. Player's entire hand is discarded.
4. Player now receives APT income and can buy APT cards.
5. A counter window is created (can be blocked by a matching TOOL).

---

## 6. Counter Window System

1. A card with footer `"Konter: [Name]"` (not `"Keine"`) is played.
2. A `PendingAction(type="counter_window")` is created with a 15-second timeout.
3. SOC can call `attempt_counter()` with a matching `TOOL` card from hand.
4. If countered: damage is reversed, stage advancement is cancelled.
5. If not countered within 15 seconds: the action resolves as-is (deferred stage
   advances are applied).

---

## 7. Effect Parser Reference

Card text (German) is parsed into typed effects:

| Pattern | Effect | Example |
|---------|--------|---------|
| `SOC verliert N Punkte` | PointChange(SOC, −N) | "SOC-Team verliert 5 Punkte" |
| `SOC gewinnt N Punkte` | PointChange(SOC, +N) | "SOC-Team gewinnt 8 Punkte" |
| `APT erhält +N Punkte` | PointChange(APT, +N) | "APT erhält +3 Punkte" |
| `APT verliert N Punkte` | PointChange(APT, −N) | "APT verliert 5 Punkte" |
| `verdoppeln` / `verdoppelt` | CostMultiplier(×2) | "Kosten verdoppeln sich" |
| `verdreifacht` | CostMultiplier(×3) | "Kosten verdreifacht" |
| `Runde aussetzen` | SkipTurn(SOC) | "SOC muss eine Runde aussetzen" |
| `Ziehe eine Karte` | DrawCard(1, category) | "Ziehe 1 zusätzliche TOOL-Karte" |
| `Negiert` | NegateNext(type) | "Negiert die nächste BUG-Karte" |
| `Deckt … auf` | RevealCard(APT) | "Deckt die nächste APT-Aktion auf" |

---

## 8. Special Mechanics

### Emergency Credit (SOC only)

- **Once per game per SOC player.**
- Resets points to 40.
- Discards hand down to 1 card (keeps first card).

### Deck Recycling

When a deck is empty, all players' `played_cards` of that category are shuffled
back into the deck.

### Free Card Limit

Max 2 cost-0 cards per side per round (tracked via
`free_cards_played_soc` / `free_cards_played_apt`).

---

## 9. Card Counts

| Category    | Count | Notes |
|-------------|-------|-------|
| APT TARGETS | 8     | Win condition cards |
| APT_TOOLS   | 39    | 10 RECON, 23 LATERAL, 6 IMPACT |
| DEFENSE     | 17    | Point gain |
| EVENT       | 59    | 19 negative, 40 positive |
| INSIDER     | 27    | Betrayal cards |
| TOOL        | 30    | Utility / counter |
| MANAGEMENT  | 10    | Disruption |
| **Total**   | **190** | |

---

## 10. Game State Summary

Key runtime state tracked by the engine:

```
GameState:
  round_number    1–8
  phase           SETUP | BUDGET | EVENT | ACTION | CLEANUP | GAME_OVER
  sub_phase       a | b | c  (only during ACTION)
  cost_multiplier float (default 1.0)
  synergy_chain   [RECON, LATERAL, IMPACT]
  apt_target_stage  0–5
  winner          null | SOC | APT
  win_reason      null | target_completed | soc_points_zero | ...

PlayerGameState (per player):
  points          current balance
  hand            cards in hand
  played_cards    used cards (for deck recycling)
  active_effects  persistent TOOL effects
  insider_card_id hidden card
  insider_triggered  bool
  switched_to_apt    bool
  phase_ready        bool
```
