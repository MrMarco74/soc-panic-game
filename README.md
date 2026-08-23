# SOC-PANIC

![License](https://img.shields.io/badge/license-MIT-blue.svg) ![Language](https://img.shields.io/badge/language-HTML-informational.svg) ![AI generated](https://img.shields.io/badge/AI-generated-8A2BE2.svg)

SOC-PANIC is an educational/recreational card game simulating cybersecurity
battles between a Security Operations Center (SOC) team and an Advanced
Persistent Threat (APT) team. Content is primarily in German.

The game is played across eight card types (APT TARGETS, APT TOOLS, EVENT,
MANAGEMENT, DEFENSE, INSIDER, BUG, TOOL), backed by a real-time multiplayer
PHP game server, a web frontend, card-generation tooling, and 3D-printable
physical components.

## Repository layout

- **`php-site/`** — the active game backend and frontend: a PHP game server
  (session-driven engine, dice/counter mechanics, kill-chain win checking)
  with a PostgreSQL- or MySQL-backed persistence layer, plus its static
  frontend under `php-site/public/`.
- **`website/`** — a separate, legacy PHP app: NFC-token login, a landing
  page, and a dashboard. Independent from the game backend.
- **`Scripts/soc-panic-script/`** — Python card-generation pipeline that
  turns JSON card data (`data/*.json`) into static HTML pages.
- **`Scripts/build_static_demo.py`** — converts PHP templates to static HTML
  by resolving PHP includes.
- **`Scripts/gen_nfc_tokens.sh`** — generates NFC authentication tokens for
  physical game login.

## Running `php-site/` locally

1. Copy the config template and fill in your database credentials:
   ```bash
   cd php-site
   cp config/config.php.example config/config.php
   ```
   `config.php` supports either `pgsql` or `mysql` as `db_driver`.

2. Apply the schema and seed card data:
   ```bash
   php bin/migrate.php
   php bin/seed.php
   ```

3. Serve `php-site/public/` with your webserver of choice (or PHP's built-in
   server for local development):
   ```bash
   php -S localhost:8000 -t public
   ```

## Running the test suite

```bash
cd php-site
cp config/config.test.php.example config/config.test.php   # point at a disposable test DB
php tests/run.php                # all suites
php tests/run.php tests/GameEngineTest.php   # a single suite
```
`tests/bootstrap_db.php` drops and recreates all tables on every run — never
point `config.test.php` at a production database.

## License

MIT — see [LICENSE](LICENSE).
