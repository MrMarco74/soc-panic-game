#!/bin/bash

# ==========================================
# Konfiguration
# ==========================================
TARGET_DIR="${1:-.}"
OUTPUT_FILE="llm_security_report_$(date +%Y%m%d_%H%M%S).json"

echo "Starte Scan für LLM-Aufbereitung..."
echo "Zielverzeichnis: $TARGET_DIR"

# Temporäre Dateien für die Zwischenergebnisse
SEMGREP_TMP=$(mktemp)
TRIVY_TMP=$(mktemp)

# ==========================================
# 1. Semgrep Scan (Ausgabe als JSON)
# ==========================================
echo "Führe Semgrep aus..."
semgrep scan \
    --config "p/default" \
    --config "p/security-audit" \
    --config "p/secrets" \
    --config "p/ci" \
    --config "p/owasp-top-ten" \
    --json \
    --quiet \
    "$TARGET_DIR" > "$SEMGREP_TMP"

# ==========================================
# 2. Trivy Scan (Ausgabe als JSON)
# ==========================================
echo "Führe Trivy aus..."
trivy fs \
    --format json \
    --scanners vuln,secret,misconfig \
    --quiet \
    "$TARGET_DIR" > "$TRIVY_TMP"

# ==========================================
# 3. Zusammenführen in ein valides JSON
# ==========================================
echo "Füge Ergebnisse für das LLM zusammen..."

# Wir nutzen jq, um ein neues JSON-Objekt zu bauen, das Metadaten
# sowie die kompletten Rohdaten beider Tools enthält.
jq -n \
  --slurpfile semgrep "$SEMGREP_TMP" \
  --slurpfile trivy "$TRIVY_TMP" \
  --arg timestamp "$(date -u +"%Y-%m-%dT%H:%M:%SZ")" \
  --arg target "$TARGET_DIR" \
  '{
    "metadata": {
      "timestamp": $timestamp,
      "target": $target
    },
    "semgrep_analysis": $semgrep[0],
    "trivy_analysis": $trivy[0]
  }' > "$OUTPUT_FILE"

# ==========================================
# Abschluss & Aufräumen
# ==========================================
rm "$SEMGREP_TMP" "$TRIVY_TMP"

echo "Analyse abgeschlossen."
echo "Die Datei für das LLM liegt hier bereit: $OUTPUT_FILE"

