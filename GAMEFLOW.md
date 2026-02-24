# SOC-PANIC: Game Flow Documentation

This document describes the state machine and turn logic of the SOC-PANIC backend.

---

## 1. High-Level Game Lifecycle

SOC-PANIC operates as a lock-step state machine. All active players must signal readiness to advance through most phases.

```mermaid
graph TD
    SETUP[SETUP: Target Selection] --> BUDGET
    BUDGET[Phase 1: BUDGET] --> EVENT
    EVENT[Phase 2: EVENT] --> ACTION
    ACTION[Phase 3: ACTION Loop] --> CLEANUP
    CLEANUP[Phase 4: CLEANUP] --> WIN_CHECK{Win Condition?}
    WIN_CHECK -- No --> BUDGET
    WIN_CHECK -- Yes --> GAME_OVER[GAME OVER]
```

---

## 2. Phase Breakdown

### Phase 0: SETUP
- **Entry**: Game creation.
- **Logic**: 
  - Decks are shuffled.
  - APT draws 3 target choices.
  - Initial hands are dealt (currently 0 cards as per rules).
- **Exit**: APT calls `apt_choose_target()`. Transitions to `BUDGET`.

### Phase 1: BUDGET
- **Entry**: Automatic or via `advance_phase()`.
- **Logic**: 
  - `_start_budget_phase()` distributes base income (+8 SOC, +6 APT).
  - Bonus points from `active_effects` are applied.
  - Players can `buy_card()`.
- **Exit**: All SOC + APT players call `advance_phase()`.

### Phase 2: EVENT
- **Entry**: All players ready in `BUDGET`.
- **Logic**: 
  - `_start_event_phase()` draws a random card from EVENT, INSIDER, or MANAGEMENT.
  - If the card has a `dice_effect`, a `dice_roll` PendingAction is created.
  - If no dice, effects are applied immediately via `_apply_event_phase_card()`.
- **Exit**: All players ready + Dice resolved.

### Phase 3: ACTION (The "Tick-Tock" Loop)
Unlike other phases, the ACTION phase has sub-phases (`a`, `b`, `c`) that loop until the APT decides to end the round.

#### 3a: SOC Preparation
- **Who acts**: SOC players.
- **Logic**: SOC plays cards face-down (`play_card_facedown()`).
- **Advance**: `advance_phase()` by all SOC players moves state to `3b`.

#### 3b: APT Action
- **Who acts**: APT player.
- **Logic**:
  - APT plays an `APT_TOOLS` card.
  - **Auto-Reveal**: If SOC has a face-down card matching the attack's counter requirement, the attack is negated immediately.
  - If no match, a **Counter Window** is opened (`_create_counter_window`).
- **Advance**:
  - If APT plays a card, moves to `3c`.
  - If APT calls `advance_phase()` while no action is pending, moves to `CLEANUP`.

#### 3c: SOC Response
- **Who acts**: SOC players.
- **Logic**:
  - `attempt_counter()`: SOC plays a card to negate the attack.
  - `decline_counter()`: SOC accepts damage.
  - Timeout (15s): Auto-resolves effects.
- **Advance**: Moves back to `3b` after resolution.

---

## 3. Win Conditions

Win conditions are checked at the end of every `buy_card`, `play_card`, and at the end of each round (`CLEANUP`).

| Side | Condition | Logic |
| :--- | :--- | :--- |
| **APT** | `target_completed` | APT stage >= Max required stage. |
| **APT** | `soc_points_zero` | All SOC players at <= 0 points. |
| **APT** | `soc_decks_empty` | DEFENSE and TOOL decks are out of cards. |
| **SOC** | `apt_points_zero` | APT player at <= 0 points. |
| **SOC** | `apt_decks_empty` | APT_TOOLS and INSIDER decks are out of cards. |
| **SOC** | `apt_stalled` | APT failed to advance stage for 3 consecutive rounds. |
| **SOC** | `survived_all_rounds` | Round 8 cleanup finished without APT win. |

---

## 4. Special State Transitions

- **Emergency Credit**: Resets SOC points to 40, discards hand to 1. Triggered via `use_emergency_credit()`.
- **Insider Betrayal**: SOC player plays an `INSIDER` card. They switch to the APT side, discard their hand, and receive APT income.
- **Synergy Chain**: APT plays RECON -> LATERAL -> IMPACT to gain a +15 point bonus.
