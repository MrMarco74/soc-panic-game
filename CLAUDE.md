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

### Druckfertige Spielkarten erzeugen (PDF)
```bash
cd Scripts/soc-panic-script
python3 generate_for_print.py                          # beide Profile, alle Kategorien
python3 generate_for_print.py --profile pnp            # nur Print-and-Play
python3 generate_for_print.py --category "APT TOOLS"   # eine Kategorie
```
Zwei Ausgabeprofile im Pokerformat 63x88 mm nach `dist/`:
`soc-panic-pnp.pdf` (A4-Boegen mit 3x3 Karten, Schnittmarken, Rueckseiten fuer
Duplexdruck gespiegelt) und `soc-panic-druckerei.pdf` (eine Karte pro Seite,
69x94 mm inkl. 3 mm Beschnitt, fuer Druckdienstleister).

Das Kartenlayout kommt unveraendert aus `generate_for_web.card_to_html()` plus
`website/soc-panic/css/cards.css`; `print.css` skaliert es auf Pokerformat.
Die Layout-Mathematik steht in `print_layout.py` (Tests: `python3 -m pytest tests/`).

Gerendert wird mit Chrome Headless, und zwar blockweise: ein kompletter Satz in
einem Dokument sprengt den Arbeitsspeicher, weil Chrome die Seiten in
Druckaufloesung rasterisiert. Die Teil-PDFs fuegt `pdfunite` (Paket
`poppler-utils`) zusammen. Ein voller Lauf ueber beide Profile dauert rund
18 Minuten.

`--chunk-size` steuert den Kompromiss: kleinere Bloecke brauchen weniger
Speicher, blaehen die Datei aber auf, weil `pdfunite` die Hintergrundbilder pro
Teil-PDF erneut einbettet. Gemessen ueber alle 301 Karten — 27 Karten pro Block
(Voreinstellung, speicherschonend): 100 MB + 74 MB; 45 Karten pro Block:
69 MB + 51 MB, scheitert auf einer Maschine mit 16 GB aber gelegentlich am
Speicher.

Icons kommen aus zwei Verzeichnissen, die der Generator uebereinanderlegt:
`images/icons/` (Kartengrafiken, hat Vorrang) und `php-site/public/icons/`
(Symbole der Erweiterungskarten: `skull.png`, `gear.png`, `lock.png` u.a.).
INSIDER teilt sich die Rueckseite mit BUG — ein eigenes Artwork existiert nicht,
`_Archive_/gfx/backsides/insider.png` ist byte-identisch mit `bug.png`.

Der farbige Kartenrahmen sitzt 2 mm innerhalb der Schnittkante
(`FRAME_INSET_MM`), damit die Schnitttoleranz von rund einem halben Millimeter
ihn nicht ungleichmaessig breit erscheinen laesst. Gezeichnet wird er von
`.card::after` in `--meta-color`; der Originalrahmen der Karte bleibt als
transparenter Platzhalter stehen, damit das Innenlayout dem Web-Design
entspricht.

Offen: `chip.png` gibt es nirgends im Repo; die vier betroffenen Karten
bekommen im Druck das Kategorie-Icon. Die generierten Website-Seiten sind davon
nicht betroffen — `generate_for_web.py` laeuft auf
`cards_enhanced_balanced_v3_minified.json`, das die Erweiterungskarten nicht
enthaelt.

### Deploy php-site auf den Hetzner-Webspace
```bash
./deploy.sh --dry-run      # zeigt, was sich aendert (Inhaltsvergleich, kein Zeitstempel)
./deploy.sh                # rsync ueber SSH nach public_html/soc-panic/game/
./deploy.sh --verify-only  # prueft nur die Live-URLs
```
Quelle ist `php-site/`, kein Build-Schritt. Docroot von game.soc-panic.de ist
`<remote-path>/public/`; der App-Baum darueber ist per `.htaccess` gesperrt.
`config/config.php` (produktive DB-Zugangsdaten, nur serverseitig) ist fest vom
Upload ausgenommen — ebenso `tests/`, `testmanager/` und `dev-router.php`.

Fuer einen eigenen FTP-User ohne SSH-Zugang:
`HETZNER_FTP_USER=... HETZNER_FTP_PASS=... ./deploy.sh --method ftp --remote-path <dir>/`
Ziel und Live-URL lassen sich per `SOCPANIC_REMOTE_PATH` / `SOCPANIC_LIVE_URL`
oder den Argumenten umstellen.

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

<!-- dgc-policy-v11 -->
# Dual-Graph Context Policy

This project uses a local dual-graph MCP server for efficient context retrieval.

## MANDATORY: Always follow this order

1. **Call `graph_continue` first** — before any file exploration, grep, or code reading.

2. **If `graph_continue` returns `needs_project=true`**: call `graph_scan` with the
   current project directory (`pwd`). Do NOT ask the user.

3. **If `graph_continue` returns `skip=true`**: project has fewer than 5 files.
   Do NOT do broad or recursive exploration. Read only specific files if their names
   are mentioned, or ask the user what to work on.

4. **Read `recommended_files`** using `graph_read` — **one call per file**.
   - `graph_read` accepts a single `file` parameter (string). Call it separately for each
     recommended file. Do NOT pass an array or batch multiple files into one call.
   - `recommended_files` may contain `file::symbol` entries (e.g. `src/auth.ts::handleLogin`).
     Pass them verbatim to `graph_read(file: "src/auth.ts::handleLogin")` — it reads only
     that symbol's lines, not the full file.
   - Example: if `recommended_files` is `["src/auth.ts::handleLogin", "src/db.ts"]`,
     call `graph_read(file: "src/auth.ts::handleLogin")` and `graph_read(file: "src/db.ts")`
     as two separate calls (they can be parallel).

5. **Check `confidence` and obey the caps strictly:**
   - `confidence=high` -> Stop. Do NOT grep or explore further.
   - `confidence=medium` -> If recommended files are insufficient, call `fallback_rg`
     at most `max_supplementary_greps` time(s) with specific terms, then `graph_read`
     at most `max_supplementary_files` additional file(s). Then stop.
   - `confidence=low` -> Call `fallback_rg` at most `max_supplementary_greps` time(s),
     then `graph_read` at most `max_supplementary_files` file(s). Then stop.

## Token Usage

A `token-counter` MCP is available for tracking live token usage.

- To check how many tokens a large file or text will cost **before** reading it:
  `count_tokens({text: "<content>"})`
- To log actual usage after a task completes (if the user asks):
  `log_usage({input_tokens: <est>, output_tokens: <est>, description: "<task>"})`
- To show the user their running session cost:
  `get_session_stats()`

Live dashboard URL is printed at startup next to "Token usage".

## Rules

- Do NOT use `rg`, `grep`, or bash file exploration before calling `graph_continue`.
- Do NOT do broad/recursive exploration at any confidence level.
- `max_supplementary_greps` and `max_supplementary_files` are hard caps - never exceed them.
- Do NOT dump full chat history.
- Do NOT call `graph_retrieve` more than once per turn.
- After edits, call `graph_register_edit` with the changed files. Use `file::symbol` notation (e.g. `src/auth.ts::handleLogin`) when the edit targets a specific function, class, or hook.

## Context Store

Whenever you make a decision, identify a task, note a next step, fact, or blocker during a conversation, call `graph_add_memory`.

**To add an entry:**
```
graph_add_memory(type="decision|task|next|fact|blocker", content="one sentence max 15 words", tags=["topic"], files=["relevant/file.ts"])
```

**Do NOT write context-store.json directly** — always use `graph_add_memory`. It applies pruning and keeps the store healthy.

**Rules:**
- Only log things worth remembering across sessions (not every minor detail)
- `content` must be under 15 words
- `files` lists the files this decision/task relates to (can be empty)
- Log immediately when the item arises — not at session end

## Session End

When the user signals they are done (e.g. "bye", "done", "wrap up", "end session"), proactively update `CONTEXT.md` in the project root with:
- **Current Task**: one sentence on what was being worked on
- **Key Decisions**: bullet list, max 3 items
- **Next Steps**: bullet list, max 3 items

Keep `CONTEXT.md` under 20 lines total. Do NOT summarize the full conversation — only what's needed to resume next session.
