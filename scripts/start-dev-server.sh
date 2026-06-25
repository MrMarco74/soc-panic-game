#!/usr/bin/env bash
# =============================================================================
# SOC-PANIC Digital — Lokaler PHP-Entwicklungsserver
# =============================================================================
# Startet:
#   1. PostgreSQL (via Docker, Port 5432)
#   2. PHP Built-in Webserver (Port 8080) mit Router-Script für .htaccess-Routing
#   3. Öffnet den Browser automatisch (optional)
#
# Voraussetzungen:
#   - PHP >= 8.1 mit pdo_pgsql Extension  (sudo apt install php-pgsql php-cli)
#   - Docker (für die Datenbank)
#   - config/config.php  (aus config.php.example anlegen, falls noch nicht vorhanden)
# =============================================================================

set -euo pipefail

# ── Konfigurierbare Variablen ─────────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
PHP_SITE="${PROJECT_ROOT}/php-site"

PHP_HOST="localhost"
PHP_PORT="${PHP_PORT:-8080}"

DB_CONTAINER="socpanic-dev-db"
DB_NAME="socpanic_dev"
DB_USER="socpanic_dev"
DB_PASS="socpanic_dev"
DB_PORT="${DB_PORT:-5432}"

CONFIG_FILE="${PHP_SITE}/config/config.php"
CONFIG_EXAMPLE="${PHP_SITE}/config/config.php.example"
ROUTER_SCRIPT="${PHP_SITE}/public/dev-router.php"

OPEN_BROWSER="${OPEN_BROWSER:-true}"
AUTO_MIGRATE="${AUTO_MIGRATE:-true}"

# ── Farben ─────────────────────────────────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
RESET='\033[0m'

log()  { echo -e "${CYAN}[SOC-DEV]${RESET} $*"; }
ok()   { echo -e "${GREEN}[  OK  ]${RESET} $*"; }
warn() { echo -e "${YELLOW}[ WARN ]${RESET} $*"; }
err()  { echo -e "${RED}[ ERR  ]${RESET} $*"; }
sep()  { echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${RESET}"; }

# ── Aufräumen bei Abbruch ──────────────────────────────────────────────────────
PHP_PID=""
cleanup() {
    echo ""
    log "Beende Server..."
    if [[ -n "$PHP_PID" ]] && kill -0 "$PHP_PID" 2>/dev/null; then
        kill "$PHP_PID" && ok "PHP-Server gestoppt (PID $PHP_PID)"
    fi
    log "PostgreSQL-Container läuft weiter (${DB_CONTAINER})."
    log "Zum Stoppen: ${BOLD}docker stop ${DB_CONTAINER}${RESET}"
    sep
    exit 0
}
trap cleanup SIGINT SIGTERM

# ══════════════════════════════════════════════════════════════════════════════
sep
echo -e "${BOLD}${CYAN}  SOC-PANIC Digital — Lokaler Entwicklungsserver${RESET}"
sep

# ── 1. Voraussetzungen prüfen ─────────────────────────────────────────────────
log "Prüfe Voraussetzungen..."

if ! command -v php &>/dev/null; then
    err "PHP nicht gefunden! Bitte installieren:"
    err "  sudo apt install php-cli php-pgsql php-mbstring"
    exit 1
fi

PHP_VERSION=$(php -r "echo PHP_MAJOR_VERSION . '.' . PHP_MINOR_VERSION;")
ok "PHP ${PHP_VERSION} gefunden: $(command -v php)"

# pdo_pgsql Extension prüfen
if ! php -m 2>/dev/null | grep -q "pdo_pgsql"; then
    err "PHP-Extension pdo_pgsql fehlt!"
    err "  sudo apt install php-pgsql"
    exit 1
fi
ok "Extension pdo_pgsql vorhanden"

if ! command -v docker &>/dev/null; then
    err "Docker nicht gefunden! Bitte installieren: https://docs.docker.com/get-docker/"
    exit 1
fi
ok "Docker gefunden: $(docker --version | cut -d' ' -f3 | tr -d ',')"

# ── 2. config.php anlegen falls nicht vorhanden ────────────────────────────────
if [[ ! -f "$CONFIG_FILE" ]]; then
    warn "config/config.php nicht gefunden — erstelle Dev-Config automatisch..."
    cat > "$CONFIG_FILE" <<PHPEOF
<?php
// Automatisch erstellt von start-dev-server.sh — für lokale Entwicklung
return [
    'db_driver'     => 'pgsql',
    'db_dsn'        => 'pgsql:host=127.0.0.1;port=${DB_PORT};dbname=${DB_NAME}',
    'db_user'       => '${DB_USER}',
    'db_password'   => '${DB_PASS}',
    'card_data_dir' => __DIR__ . '/../data',
    'env'           => 'dev',
];
PHPEOF
    ok "config/config.php erstellt (Dev-Modus, lokale DB)"
else
    ok "config/config.php gefunden"
fi

# ── 3. Dev-Router-Script anlegen (PHP built-in server braucht keinen .htaccess) ─
log "Erstelle PHP-Router-Script für den Built-in-Server..."
cat > "$ROUTER_SCRIPT" <<'PHPEOF'
<?php
/**
 * Router für PHPs Built-in-Webserver.
 * Übernimmt die Funktion der .htaccess-Regeln:
 *   - Statische Dateien (CSS, JS, Bilder, HTML) direkt ausliefern
 *   - Alles andere → index.php
 */
$uri = $_SERVER['REQUEST_URI'];
$path = parse_url($uri, PHP_URL_PATH);
$file = __DIR__ . $path;

// Statische Datei direkt ausliefern?
if ($path !== '/' && file_exists($file) && is_file($file)) {
    // MIME-Type setzen
    $ext = strtolower(pathinfo($file, PATHINFO_EXTENSION));
    $mime = [
        'html' => 'text/html',
        'htm'  => 'text/html',
        'css'  => 'text/css',
        'js'   => 'application/javascript',
        'json' => 'application/json',
        'png'  => 'image/png',
        'jpg'  => 'image/jpeg',
        'jpeg' => 'image/jpeg',
        'gif'  => 'image/gif',
        'svg'  => 'image/svg+xml',
        'ico'  => 'image/x-icon',
        'woff' => 'font/woff',
        'woff2'=> 'font/woff2',
        'ttf'  => 'font/ttf',
        'mp3'  => 'audio/mpeg',
        'mp4'  => 'video/mp4',
        'webp' => 'image/webp',
        'pdf'  => 'application/pdf',
        'txt'  => 'text/plain',
        'xml'  => 'application/xml',
        'webmanifest' => 'application/manifest+json',
    ];
    if (isset($mime[$ext])) {
        header('Content-Type: ' . $mime[$ext]);
    }
    return false; // PHP built-in server liefert die Datei selbst aus
}

// Alles andere → Front-Controller
require_once __DIR__ . '/index.php';
PHPEOF
ok "Router-Script erstellt: ${ROUTER_SCRIPT}"

# ── 4. PostgreSQL via Docker starten ──────────────────────────────────────────
sep
log "Starte PostgreSQL-Container..."

if docker ps --format '{{.Names}}' | grep -q "^${DB_CONTAINER}$"; then
    ok "Container '${DB_CONTAINER}' läuft bereits"
elif docker ps -a --format '{{.Names}}' | grep -q "^${DB_CONTAINER}$"; then
    log "Starte gestoppten Container '${DB_CONTAINER}' neu..."
    docker start "${DB_CONTAINER}" >/dev/null
    ok "Container neu gestartet"
else
    log "Erstelle neuen PostgreSQL-Container '${DB_CONTAINER}'..."
    docker run -d \
        --name "${DB_CONTAINER}" \
        -e POSTGRES_DB="${DB_NAME}" \
        -e POSTGRES_USER="${DB_USER}" \
        -e POSTGRES_PASSWORD="${DB_PASS}" \
        -p "${DB_PORT}:5432" \
        postgres:16-alpine \
        >/dev/null
    ok "Container '${DB_CONTAINER}' erstellt und gestartet"
fi

# Auf DB warten
log "Warte auf PostgreSQL (max. 30 Sek.)..."
RETRIES=30
until docker exec "${DB_CONTAINER}" pg_isready -U "${DB_USER}" -q 2>/dev/null; do
    RETRIES=$((RETRIES - 1))
    if [[ $RETRIES -le 0 ]]; then
        err "PostgreSQL startet nicht! Prüfe: docker logs ${DB_CONTAINER}"
        exit 1
    fi
    sleep 1
done
ok "PostgreSQL bereit auf Port ${DB_PORT}"

# ── 5. SQL-Migrations ausführen (falls vorhanden) ─────────────────────────────
SQL_DIR="${PHP_SITE}/sql"
if [[ "$AUTO_MIGRATE" == "true" && -d "$SQL_DIR" ]]; then
    MIGRATION_FILES=("${SQL_DIR}"/schema*.sql "${SQL_DIR}"/migrations*.sql 2>/dev/null || true)
    # Alle .sql-Dateien sortiert ausführen
    SQL_FILES=()
    while IFS= read -r -d '' f; do
        SQL_FILES+=("$f")
    done < <(find "$SQL_DIR" -maxdepth 1 -name "*.sql" -print0 2>/dev/null | sort -z)

    if [[ ${#SQL_FILES[@]} -gt 0 ]]; then
        log "Führe SQL-Migrations aus (${#SQL_FILES[@]} Dateien)..."
        for sql_file in "${SQL_FILES[@]}"; do
            fname=$(basename "$sql_file")
            if docker exec -i "${DB_CONTAINER}" \
                psql -U "${DB_USER}" -d "${DB_NAME}" \
                -f - < "$sql_file" >/dev/null 2>&1; then
                ok "  ✓ ${fname}"
            else
                warn "  ⚠ ${fname} (Fehler ignoriert — Tabellen existieren möglicherweise bereits)"
            fi
        done
    else
        log "Keine SQL-Migrations gefunden in ${SQL_DIR}"
    fi
fi

# ── 6. PHP Seed-Daten einspielen (falls bin/seed.php existiert) ───────────────
SEED_SCRIPT="${PHP_SITE}/bin/seed.php"
if [[ -f "$SEED_SCRIPT" ]]; then
    log "Spiele Seed-Daten ein (${SEED_SCRIPT})..."
    if php "$SEED_SCRIPT" 2>&1 | grep -v "^$" | head -5; then
        ok "Seed abgeschlossen"
    else
        warn "Seed möglicherweise fehlgeschlagen — Logs prüfen"
    fi
fi

# ── 7. PHP Built-in-Server starten ────────────────────────────────────────────
sep
log "Starte PHP Built-in-Server..."
log "  Document-Root : ${PHP_SITE}/public"
log "  Router-Script : ${ROUTER_SCRIPT}"
log "  URL           : http://${PHP_HOST}:${PHP_PORT}"
echo ""

# Browser öffnen (nach kurzem Delay)
if [[ "$OPEN_BROWSER" == "true" ]]; then
    (sleep 1.5 && \
        if command -v xdg-open &>/dev/null; then
            xdg-open "http://${PHP_HOST}:${PHP_PORT}" 2>/dev/null
        elif command -v open &>/dev/null; then
            open "http://${PHP_HOST}:${PHP_PORT}" 2>/dev/null
        fi
    ) &
fi

sep
echo -e "${BOLD}${GREEN}  Server läuft! Drücke Ctrl+C zum Beenden.${RESET}"
echo -e "  ${BOLD}URL:${RESET}        http://${PHP_HOST}:${PHP_PORT}"
echo -e "  ${BOLD}PHP-API:${RESET}    http://${PHP_HOST}:${PHP_PORT}/api/cards"
echo -e "  ${BOLD}DB-Port:${RESET}    ${DB_PORT}  (User: ${DB_USER} / PW: ${DB_PASS})"
sep
echo ""

# PHP-Server im Vordergrund starten (damit Logs sichtbar sind)
php \
    -d display_errors=1 \
    -d error_reporting=E_ALL \
    -d date.timezone=Europe/Berlin \
    -S "${PHP_HOST}:${PHP_PORT}" \
    -t "${PHP_SITE}/public" \
    "${ROUTER_SCRIPT}" &
PHP_PID=$!

# Warten bis der Prozess endet oder Ctrl+C gedrückt wird
wait "$PHP_PID"
