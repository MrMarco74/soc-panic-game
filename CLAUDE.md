# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

SOC-PANIC is an educational/recreational card game simulating cybersecurity battles between an SOC (Security Operations Center) team and an APT (Advanced Persistent Threat) team. The project includes a real-time multiplayer game backend, a web frontend, card generation tooling, and 3D-printable physical components. Content is primarily in German.

## Architecture

The system has three main layers that run together via Docker Compose:

1. **game-backend/** — FastAPI (Python 3.12) real-time game server with WebSocket support, PostgreSQL persistence via SQLAlchemy async, and game state management. Entry point: `app/main.py` → `app:app`.
2. **mockups/** — Static HTML/JS/CSS game frontend served by nginx. Connects to backend via REST (`/api/`) and WebSocket (`/ws/{room_code}/{player_id}`). Key files: `js/api.js` (API client), `js/game.js` (game logic), `js/renderer.js` (UI rendering).
3. **nginx/** — Reverse proxy routing `/api/` and `/ws/` to the backend, serving `mockups/` as static files with SPA fallback.

Supporting components:
- **Scripts/soc-panic-script/** — Python card generation pipeline: JSON card data (`data/*.json`) → `generate_for_web.py` → HTML pages in `website/soc-panic/categories_output/`
- **Scripts/build_static_demo.py** — Converts PHP templates to static HTML by resolving PHP includes
- **Scripts/gen_nfc_tokens.sh** — Generates NFC authentication tokens for physical game login
- **website/** — Legacy PHP web app (NFC token auth, landing page, dashboard). Separate from the game backend.

## Game Rules & Mechanics
For a complete reference of game mechanics, card types, and win conditions (designed for LLM context), see:
`game-backend/app/recorder/game_rules_llm.md`

## Game Backend Structure

- `app/engine/game_engine.py` — Core `GameEngine` class orchestrating game flow (setup, card play, phases, rounds, win conditions)
- `app/engine/card_loader.py` — Seeds card data from JSON files into PostgreSQL
- `app/engine/effect_parser.py` — Parses card effect strings into typed actions (PointChange, DrawCard, SkipTurn, etc.)
- `app/engine/counter_system.py` — Counter-card mechanics (timed response window)
- `app/engine/dice.py` — Dice rolling for event resolution
- `app/engine/win_checker.py` — APT kill-chain stage tracking and win condition evaluation
- `app/models/db_models.py` — SQLAlchemy ORM models (Room, Player, GameState, Card, Deck, etc.)
- `app/models/schemas.py` — Pydantic request/response schemas
- `app/api/routes_http.py` — REST endpoints (rooms, players, game actions)
- `app/api/routes_ws.py` — WebSocket endpoint for real-time game communication
- `app/ws/broadcaster.py` — WebSocket connection manager for broadcasting state updates
- `app/ws/state_sync.py` — Builds full game state snapshots for clients
- `app/rooms/room_manager.py` — In-memory room lifecycle management
- `app/recorder/` — Game session recording for replay/analysis
- `app/config.py` — Game settings via pydantic-settings (env vars, game balance constants like income, hand limits, starting points)

## Card Categories

Eight card types: APT TARGETS, APT TOOLS, EVENT, MANAGEMENT, DEFENSE, INSIDER, BUG, TOOL. Card data lives in `Scripts/soc-panic-script/data/` as JSON files. A separate `cyrem_trainings.json` defines CYREM training scenarios. The backend seeds these into PostgreSQL on first startup.

## Key Commands

### Run full stack (dev mode with hot-reload)
```bash
docker compose -f docker-compose.dev.yml up --build
```
Frontend: http://localhost:8080 | Backend API: http://localhost:8002 | DB: localhost:5433

### Run full stack (production-like)
```bash
docker compose up --build
```
Frontend + API: http://localhost:8001

### Run backend tests
Tests require a PostgreSQL instance (the dev compose exposes one on port 5433). Create a `socpanic_test` database first.
```bash
cd game-backend
# Ensure test DB exists: createdb -h localhost -p 5433 -U socpanic socpanic_test
pytest                          # all tests
pytest tests/test_game_engine.py  # single file
pytest -k "test_setup"          # by name pattern
```
Tests use `pytest-asyncio` with `asyncio_mode = auto`. The conftest provides `db`, `settings`, `card_data_dir`, and `mock_dice_roll` fixtures. Tests connect to `TEST_DATABASE_URL` (default: `postgresql+asyncpg://socpanic:socpanic@localhost:5433/socpanic_test`).

### Generate HTML cards from JSON data
```bash
cd Scripts/soc-panic-script
source venv/bin/activate
python3 generate_for_web.py
```

### Generate NFC tokens
```bash
./Scripts/gen_nfc_tokens.sh <count> [hex|base64url] [output.csv]
```

## Tech Stack

- **FastAPI + Uvicorn** — Async game backend with WebSocket support
- **PostgreSQL 16** + **SQLAlchemy 2 async** + **asyncpg** — Game state persistence
- **Alembic** — Database migrations (`game-backend/alembic/`)
- **Pydantic v2** — Request/response validation and settings management
- **pytest + pytest-asyncio + httpx** — Backend test suite
- **Python 3.12** (card generation scripts) — stdlib only, venv in `Scripts/soc-panic-script/venv/`
- **HTML5/CSS3/JS** — Frontend in `mockups/`, no build step
- **nginx** — Reverse proxy and static file serving
- **Docker Compose** — Orchestration (`docker-compose.yml` for prod, `docker-compose.dev.yml` for dev with hot-reload)

## Web App Auth Flow (Legacy)

The `website/` directory contains a separate PHP app. Players authenticate via NFC token passed as a GET parameter to `login.php`, which creates a PHP session. No database — auth state is session-based with file-based flag storage. This is independent from the game backend.
