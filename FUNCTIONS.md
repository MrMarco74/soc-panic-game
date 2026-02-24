# SOC-PANIC: Function Documentation

This document provides an overview of the key functions and methods in the `game-backend` to assist in reworking the gameflow.

---

## 1. Core Game Engine (`GameEngine` class)
Location: [game_engine.py](file:///home/user/Documents/gitlab/soc-panic_digital/game-backend/app/engine/game_engine.py)

The `GameEngine` is the central coordinator for all game state transitions and card interactions.

### Game Setup & Lifecycle
- `setup_game(room_id)`: Initializes a new game instance for a room, creating decks and dealing initial cards.
- `advance_phase(game_state_id, player_id)`: The primary driver of the game loop. Advances the game through BUDGET, EVENT, ACTION, and CLEANUP phases when all players are ready.
- `_start_phase(gs)`: Internal routine to initialize the specific state required for a new phase.
- `_end_round(gs)`: Increments round counters, checks win conditions, and resets state for the next round.

### Player Actions
- `play_card(game_state_id, player_id, card_instance_id)`: The main entry point for playing any card from hand. Routes to specific handlers (`_play_apt_tool`, `_play_tool`, etc.).
- `play_card_facedown(game_state_id, player_id, card_instance_id)`: Allows SOC players to prepare defenses during Phase 3a.
- `activate_facedown_card(game_state_id, player_id, card_instance_id)`: Reveals and triggers a face-down card during the SOC response window.
- `buy_card(game_state_id, player_id, category)`: Handles purchasing cards from the shop.
- `use_emergency_credit(gs_id, p_id)`: Triggers the once-per-game SOC emergency recovery.

### Action Resolution & Logic
- `_create_counter_window(gs, card, player)`: Opens the 15-second window for SOC to respond to APT attacks.
- `attempt_counter(gs_id, p_id, card_id)`: Resolves an `attempt_counter` action by matching slugs and reversing damage if successful.
- `resolve_dice(gs_id, roll, p_id)`: Applies effects based on a 1d6 roll for EVENT cards or specific tool effects.
- `advance_stage(gs_id, p_id, target_stage)`: Progresses the APT kill chain (Stage 0 to 4).

---

## 2. Game Logic Subsystems

### Win Conditions
Location: [win_checker.py](file:///home/user/Documents/gitlab/soc-panic_digital/game-backend/app/engine/win_checker.py)
- `check_win(...)`: Evaluates all victory conditions (points at 0, decks empty, target completed, round 8 survival).
- `parse_stages_from_card(card_text)`: Extracts the kill chain requirements from APT target cards.

### Counter System
Location: [counter_system.py](file:///home/user/Documents/gitlab/soc-panic_digital/game-backend/app/engine/counter_system.py)
- `parse_counter_from_footer(footer)`: Extracts the "Konter: [Name]" requirement from card metadata.
- `can_counter(player_hand, counter_name)`: Utility to check if a player possesses a valid counter card.

### Dice Mechanics
Location: [dice.py](file:///home/user/Documents/gitlab/soc-panic_digital/game-backend/app/engine/dice.py)
- `resolve_event_dice(card_dice_effect, roll)`: Maps a 1-6 roll to specific `on_1`, `on_normal`, or `on_6` strings and point values.

---

## 3. Parsing & Initialization

### Effect Parser
Location: [effect_parser.py](file:///home/user/Documents/gitlab/soc-panic_digital/game-backend/app/engine/effect_parser.py)
- `parse_card_effects(text_lines, ...)`: The "brain" of the engine's card interpretation. It parses German text rules into typed objects like `PointChange`, `CostMultiplier`, and `SkipTurn`.

### Card Loader
Location: [card_loader.py](file:///home/user/Documents/gitlab/soc-panic_digital/game-backend/app/engine/card_loader.py)
- `seed_cards(db, data_dir)`: Imports card definitions from the `data/*.json` files into the database.

---

## 4. API & Communication

### WebSocket Handlers
Location: [routes_ws.py](file:///home/user/Documents/gitlab/soc-panic_digital/game-backend/app/api/routes_ws.py)
- `_handle_message(...)`: The main router for incoming frontend messages. It translates JSON message types (e.g., `"play_card"`, `"advance_phase"`) into `GameEngine` method calls.

### Room Management
Location: [room_manager.py](file:///home/user/Documents/gitlab/soc-panic_digital/game-backend/app/rooms/room_manager.py)
- `create_room(...)`, `join_room(...)`: Manages the lobby state and player assignments before a game starts.
