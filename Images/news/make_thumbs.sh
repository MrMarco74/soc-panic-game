#!/bin/bash
set -e # Abbruch bei Fehlern (Safety First)

# Konfiguration
SOURCE_DIR="."
THUMB_DIR="thumbs"
MAX_SIZE="400x400" # Max Breite x Max Höhe

# Check ob ImageMagick installiert ist
if ! command -v convert &> /dev/null; then
    echo "❌ Fehler: ImageMagick ('convert') ist nicht installiert."
    echo "   Bitte installiere es mit: sudo apt-get install imagemagick"
    exit 1
fi

# Zielverzeichnis erstellen, falls nicht vorhanden
if [ ! -d "$THUMB_DIR" ]; then
    mkdir -p "$THUMB_DIR"
    echo "📂 Verzeichnis '$THUMB_DIR' erstellt."
fi

echo "🚀 Starte Thumbnail-Erstellung..."

# Loop über alle jpg, png, jpeg (case insensitive)
shopt -s nullglob nocaseglob
for img in *.jpg *.jpeg *.png; do
    # Prüfen ob Datei existiert (falls glob leer ist)
    [ -f "$img" ] || continue

    # Dateiname ohne Pfad
    filename=$(basename "$img")
    
    echo "   Bearbeite: $img"
    
    # Konvertierung:
    # -resize: Skaliert, behält Seitenverhältnis
    # -strip: Entfernt ALLE Metadaten (Exif, GPS, Kamera-Info) -> Privacy/Security!
    # -quality: Komprimierung für Web
    convert "$img" -resize "$MAX_SIZE>" -strip -quality 85 "$THUMB_DIR/$filename"
done

echo "✅ Fertig! Thumbnails liegen in '$THUMB_DIR/'."

