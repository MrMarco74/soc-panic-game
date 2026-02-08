# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

SOC-PANIC is an educational/recreational card game simulating cybersecurity battles between an SOC (Security Operations Center) team and an APT (Advanced Persistent Threat) team. The project includes a web-based digital companion, card generation tooling, and 3D-printable physical components. Content is primarily in German.

## Architecture

- **Scripts/soc-panic-script/** — Python card generation pipeline: JSON card data (`data/*.json`) → `generate_for_web.py` → HTML category pages output to `website/soc-panic/categories_output/`
- **Scripts/build_static_demo.py** — Converts PHP templates to static HTML by resolving PHP includes, used for demo pages
- **Scripts/gen_nfc_tokens.sh** — Generates NFC authentication tokens (hex/base64url) for player login
- **website/soc-panic/** — PHP/HTML web app with NFC token-based session auth (`login.php` → `dashboard.php`), Apache `.htaccess` for URL rewrites
- **Images/** — Card artwork, symbols, logos, and game board images
- **3dprinting/** — STL/3MF models for game boxes, dice, and score counters
- **Rules/** — PDF rulebook and card overview
- **Ideen/** — German-language design docs and game mechanic concepts

## Card Categories

Eight card types with distinct CSS classes: APT TARGETS, APT TOOLS, EVENT, MANAGEMENT, DEFENSE, INSIDER, BUG, TOOL. Card data lives in `Scripts/soc-panic-script/data/` as JSON files (one per category). A separate `cyrem_trainings.json` defines CYREM training scenarios.

## Key Commands

### Generate HTML cards from JSON data
```bash
cd Scripts/soc-panic-script
source venv/bin/activate
python3 generate_for_web.py
```

### Build static demo pages from PHP templates
```bash
python3 Scripts/build_static_demo.py <input.php> <webroot> [output_dir]
```

### Generate NFC tokens
```bash
./Scripts/gen_nfc_tokens.sh <count> [hex|base64url] [output.csv]
```

## Tech Stack

- **Python 3.12** (card generation, build tooling) — venv in `Scripts/soc-panic-script/venv/`, no `requirements.txt` (uses only stdlib: json, html, re, argparse)
- **PHP** (web auth, dashboard) — session-based, no external frameworks, no database (file-based flags)
- **HTML5/CSS3** (frontend) — card effects in `css/cards.css` and `css/cards_effects.css`, responsive design with print-optimized layouts
- **Apache** — `.htaccess` with HTTPS enforcement, clean URLs, static asset caching
- **Bash** — token generation with openssl

## Web App Auth Flow

Players authenticate via NFC token passed as a GET parameter to `login.php`, which creates a PHP session. The `dashboard.php` serves as the main authenticated view. `tokens.php` handles validation. No database — auth state is session-based with file-based flag storage.
