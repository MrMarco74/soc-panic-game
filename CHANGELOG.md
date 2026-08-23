# Changelog

All notable changes to this project are documented in this file.
Format loosely follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## Unreleased

### Fixed
- Dice-triggered card effects targeting the active/rolling player
  (`target: ACTIVE`) were silently dropped instead of applying points.
- `draw_card` effects on dice-rolled event cards never fired.
- `SOC_LLM`/`APT_LLM` player roles had no room-join cap, allowing unlimited
  LLM players per side in dev mode.
- The legacy landing page's LLM game link used an empty token for returning
  visitors instead of the session-stored one.
- Added bearer-token auth support and an HTTPS default for llmproxy calls.

## 2026-06 — PHP rewrite

- Replaced the Python/FastAPI game backend and its Docker infrastructure
  with a PHP rewrite (`php-site/`): game engine, WebSocket-free real-time
  state handling, dice/counter mechanics, and kill-chain win checking.
- Refactored the PHP test suite for TestManager compatibility and added an
  `e2e_tests` directory.

## 2026-02 — Initial release

- Initial SOC-PANIC digital companion: FastAPI game backend, static
  frontend, card-generation tooling, 3D-printable physical components, and
  session recorder.
- LLM bot integration: heuristic and LLM-driven bot players, bulk
  match/simulation tooling, and lobby wizard support.
- Core gameplay: turn phases (including a dedicated event phase), dice
  rolling, card purchasing costs, win conditions for both SOC and APT
  teams.
