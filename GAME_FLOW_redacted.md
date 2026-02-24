# GAME_FLOW_redacted.md

> Derived exclusively from source code. No external documentation used.
> Sources: `game-backend/app/engine/`, `app/api/`, `app/models/`, `app/rooms/`, `app/config.py`

---

## 1. Room & Player Setup

### Room Creation (`room_manager.py`)
- `create_room()` → unique 6-char room code (charset: `ABCDEFGHJKMNPQRSTUVWXYZ2345689`), status = `LOBBY`
- `join_room()` → enforces per-role caps:

| Role | Cap |
|------|-----|
| APT | 1 |
| SOC | 4 |
| GM | 1 |
| CYREM | 1 |
| SPECTATOR | 10 |

- Joining blocked once room status leaves `LOBBY`

### Player Auth
- Each player receives a unique `token` (UUID) on create/join
- Token required for reconnect (`reconnect()`)

---

## 2. Game Initialization (`game_engine.py → setup_game()`)

1. `GameState` created:
   - `phase = "SETUP"`, `round_number = 1`, `max_rounds = 8`
   - `cost_multiplier = 1.0`, `apt_target_stage = 0`

2. Seven shuffled `Deck` objects created (one per category):
   `APT_TARGETS · APT_TOOLS · EVENT · MANAGEMENT · DEFENSE · INSIDER · TOOL`

3. `PlayerGameState` created per player with starting points:
   - **APT:** `APT_STARTING_POINTS × 2 = 40`
   - **SOC:** `SOC_STARTING_POINTS = 50`
   - GM / CYREM / SPECTATOR: `0` (observers)

4. APT is presented 3 drawn `APT_TARGET` cards and must pick one (`choose_target` WS action). The chosen card's stages define the kill-chain win path.

5. After target selection → phase transitions to **BUDGET**.

---

## 3. Phase Cycle

Each round follows this fixed sequence:

```
BUDGET → EVENT → ACTION (sub-phases a → b → c) → CLEANUP
                    ↑___________________________________|
                              (next round)
```

Rounds run from 1 to `max_rounds = 8`. Win conditions are checked after every card play and at round end.

---

## 4. BUDGET Phase

- All active SOC + APT players receive income:
  - SOC: `SOC_INCOME = 8` pts/round
  - APT: `APT_INCOME = 6` pts/round
  - Plus any active bonuses from effects
- Income breakdown stored in `stats["income_breakdown"]`
- Shop is open: SOC can buy `DEFENSE`/`TOOL`; APT can buy `APT_TOOLS`/`INSIDER`
  - All shop costs are currently `0` (free)
- Per-round counters reset: `free_cards_played_soc/apt = 0`, `stage_advanced_this_round = False`
- **Advance condition:** all SOC + APT `PlayerGameState.phase_ready = True`

---

## 5. EVENT Phase

- One card drawn from `EVENT`, `INSIDER`, or `MANAGEMENT` deck (randomly selected)
- **No dice effect on card:** effects applied immediately (PointChange, CostMultiplier, SkipTurn, DrawCard)
- **Dice effect present (`dice_effect` dict):** `PendingAction(action_type="dice_roll")` created; game blocks until the designated player sends `dice_roll` WS action
  - Roll 1 → `on_1` effect; rolls 2–5 → `on_normal`; roll 6 → `on_6`
  - Effect text parsed for target (`SOC` / `APT` / `ACTIVE`) and point delta
- **Advance condition:** all SOC + APT ready

---

## 6. ACTION Phase (Three Sub-phases)

### 6a — SOC Pre-Action (Face-Down)
- **Who acts:** SOC only
- SOC may place `DEFENSE` or `TOOL` cards face-down (`play_card_facedown` WS action)
- Cost is paid immediately; cards stored in `stats["facedown_cards"][player_id]`
- **Advance condition:** all SOC `phase_ready = True` → moves to **6b**

### 6b — APT Attack
- **Who acts:** APT only
- APT plays `APT_TOOLS` cards (`play_card` WS action)
- **Auto-reveal check:** if SOC has any face-down cards, the first one is auto-revealed and the attack is neutralized (both cards discarded, no counter window)
- **If no face-down cards:**
  - Damage applied to SOC players
  - Active defenses evaluated (DamageImmunity, DamageReduction, NegateNext, PreventCard)
  - Synergy chain updated: `gs.synergy_chain` appended with `tool_class`
    - Completing `["RECON", "LATERAL", "IMPACT"]` in order awards APT `SYNERGY_BONUS = 15` pts
  - If card footer contains `"Konter: X"` → `PendingAction(action_type="counter_window")` created with `expires_at = now + 15 s` → moves to **6c**
  - If no counter requirement → stage advancement applied immediately → stays in **6b**
- APT can end their attack turn by sending `advance_phase` → moves to **CLEANUP**

### 6c — SOC Counter / Response
- **Who acts:** SOC only
- SOC options:
  1. `counter` WS action: play a matching counter card from hand → `attempt_counter()` verifies match via `can_counter()` / `COUNTER_SLUG_MAP`; on success: damage reverted, `PendingAction` resolved
  2. `activate_facedown` WS action: activate a previously placed face-down card
  3. `decline_counter` WS action: explicitly skip → `_resolve_deferred_pa_effects()` applies stage advance
  4. Window expires after 15 s → same as decline
- After resolution → back to **6b**

---

## 7. CLEANUP Phase

- Players discard hand down to `HAND_LIMIT = 7` cards
- Round-scoped flags cleared: `skip_turn`, `extra_play`, `damage_bonus`
- `cost_multiplier` reset to `1.0`
- `synergy_chain` cleared
- Remaining `PendingAction`s resolved
- **Advance condition:** all SOC + APT ready **and** hand size ≤ 7
- After cleanup:
  - Win conditions evaluated
  - If no winner and `round_number < 8` → increment round, start **BUDGET**
  - If `round_number = 8` → end game

---

## 8. Kill-Chain Stage System

- APT target card text defines ordered stages (e.g., Stage 0 → 1 → 2 → … → N)
- Stages marked `"(Optional)"` may be skipped; final required stage = highest non-optional stage
- Stage advancement triggered when APT plays a tool with the matching `tool_class` for the current stage AND counter window resolves without a successful counter
- **One stage advance maximum per round** (`stage_advanced_this_round` flag)
- APT wins when `apt_target_stage >= final_required_stage`

**Tool class → stage mapping:**
- `RECON` → stage 0 → 1
- `LATERAL` → stage 1 → 2
- `IMPACT` → stage ≥ 2 → next stage

---

## 9. Win Conditions (`win_checker.py → check_win()`)

Checked in order after each card play and at round end:

| # | Condition | Winner | Reason key |
|---|-----------|--------|------------|
| 1 | `apt_target_stage >= final_required_stage` | APT | `target_completed` |
| 2 | All SOC players have `points <= 0` | APT | `soc_points_zero` |
| 3 | All SOC decks (`DEFENSE`, `TOOL`) empty | APT | `soc_decks_empty` |
| 4 | All APT decks (`APT_TOOLS`, `INSIDER`) empty | SOC | `apt_decks_empty` |
| 5 | `apt_stalled_rounds >= 3` (no stage advance 3 rounds in a row) | SOC | `apt_stalled` |
| 6 | Round 8 CLEANUP completes, no other winner | SOC | `survived_all_rounds` |

On win: `gs.phase = "GAME_OVER"`, `gs.winner` and `gs.win_reason` set; INSIDER betrayal penalties applied.

---

## 10. Card Effect Types (`effect_parser.py`)

| Effect | Description |
|--------|-------------|
| `PointChange(target, amount)` | Add/subtract points; target: `SOC`, `APT`, `ACTIVE`, `OPPONENT` |
| `CostMultiplier(factor)` | Multiply `gs.cost_multiplier` (e.g., `2.0` doubles all costs) |
| `SkipTurn(target)` | Block `SOC` or `APT` from playing in ACTION |
| `DrawCard(count, from_category)` | Draw N cards from a deck |
| `NegateNext(card_type)` | Next card of given type is negated |
| `RevealCard(target)` | Reveal opponent's last played card in game log |
| `DamageReduction(amount, percent, ongoing)` | Reduce incoming damage (flat, %, or persistent) |
| `DamageImmunity()` | Negate the next damage instance entirely |
| `PreventCard(card_type)` | Block next card of a specific category |
| `ExtraPlay(target)` | Grant a bonus card play |
| `DiscardCard(target, card_type, count)` | Force target side to discard N cards |
| `PeekDeck(deck)` | Reveal top card of `EVENT` or discard pile |
| `RemoveCard(card_type, count)` | Permanently remove N cards from deck |
| `DamageBonus(amount, trigger)` | Grant APT bonus damage (INSIDER cards) |

---

## 11. Special Mechanics

### Insider Betrayal
- SOC player plays an `INSIDER` card → `pgs.switched_to_apt = True`, hand discarded immediately
- Betrayal announced to all; player now acts for APT side

### Emergency Credit (SOC only)
- One-time per game per SOC player (`use_emergency_credit` WS action)
- Resets player points to `40`, discards hand to 1 card
- Tracked in `stats["emergency_credit_used"]`

### Free-Card Limit
- Cost-0 cards are limited: maximum 2 free plays per side per round
- Tracked via `stats["free_cards_played_soc"]` / `free_cards_played_apt`

---

## 12. WebSocket Action Reference (`routes_ws.py`)

### Client → Server

| `type` | Key data | Description |
|--------|----------|-------------|
| `choose_target` | `target_card_id` | APT selects kill-chain target |
| `advance_phase` | — | Signal phase-ready |
| `buy_card` | `category` | Purchase card from shop |
| `play_card` | `card_instance_id` | Play card from hand |
| `play_card_facedown` | `card_instance_id` | Place card face-down (phase 3a) |
| `activate_facedown` | `card_instance_id` | Reveal & activate face-down card |
| `advance_stage` | `target_stage` | APT advances kill-chain stage |
| `counter` | `card_instance_id` | SOC plays counter card |
| `decline_counter` | — | SOC declines counter opportunity |
| `dice_roll` | `roll` (1–6 or null) | Resolve pending dice event |
| `discard` | `card_instance_ids[]` | Discard cards during cleanup |
| `use_emergency_credit` | — | SOC emergency credit activation |
| `ready` | — | Toggle phase-ready flag |
| `end_game` | — | Force-end game |
| `pause` / `resume` | — | Pause or resume game |
| `spectator_follow` | `side` (GLOBAL/SOC/APT) | Spectator perspective switch |
| `cyrem_select` | `scenario_id` | GM/CYREM selects scenario |
| `cyrem_inject` | `text` | GM injects message to log |
| `cyrem_eval_toggle` | `key`, `value` | Toggle evaluation checklist item |
| `cyrem_notes` | `text` | Save CYREM session notes |

### Server → Client (broadcast events)

| `type` | Description |
|--------|-------------|
| `state_update` | Full role-filtered game state snapshot |
| `error` | Error message string |
| `dice_needed` | Dice roll required (includes card data) |
| `card_played` | Card play notification (player, card, effects) |
| `game_over` | Winner and reason |
| `counter_result` | Counter success/failure outcome |
| `counter_expired` | Counter window timed out |
| `player_left` | Player disconnected |
| `game_paused` / `game_resumed` | Pause state change |
| `dice_result` | Dice roll outcome (roll value, effect text, points) |

---

## 13. Game State Visibility (Role Filtering)

State snapshots are filtered per role in `ws/state_sync.py`:

| Role | Visibility |
|------|-----------|
| SOC | Own hand; APT hand hidden; target card name shown as `"???"` until revealed; own face-downs only |
| APT | Full visibility except SOC hand card details |
| GM | Full visibility |
| CYREM | Full observer view with evaluation/scenario context |
| SPECTATOR | Perspective-switchable (GLOBAL / SOC / APT) |

---

## 14. Configuration Constants (`config.py`)

| Constant | Value |
|----------|-------|
| `MAX_ROUNDS` | 8 |
| `HAND_LIMIT` | 7 |
| `SOC_INCOME` | 8 pts/round |
| `APT_INCOME` | 6 pts/round |
| `SOC_STARTING_POINTS` | 50 |
| `APT_STARTING_POINTS` | 20 (×2 = 40 in setup) |
| `COUNTER_WINDOW_MS` | 15 000 ms |
| `SYNERGY_BONUS` | 15 pts |
| `SHOP_COSTS` | 0 (all free) |
