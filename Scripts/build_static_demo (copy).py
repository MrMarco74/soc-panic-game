#!/usr/bin/env python3
import re
import sys
from pathlib import Path

CATEGORY_ICONS = {
    "apt targets": "🎯",
    "tools": "🔧",
    "event cards": "⚡",
    "insider bug": "🕵️",
    "management": "👔",
    "defense": "🛡️",
    "critical": "🔥",
}

CATEGORY_COLORS = {
    "apt targets": "#ff4d4d",
    "tools": "#2ea3ff",
    "event cards": "#ffae00",
    "insider bug": "#b800ff",
    "management": "#00b36b",
    "defense": "#008cff",
    "critical": "#ff0033",
}

# ---------------------------
#  INCLUDE PARSING
# ---------------------------

INCLUDE_PATTERN = re.compile(
    r'<\?php\s+include\s+"([^"]+)"\s*;\s*\?>',
    re.IGNORECASE
)

# Entfernt alle PHP-Blöcke
PHP_REMOVE_PATTERN = re.compile(
    r'<\?(php|=)?[\s\S]*?\?>',
    re.IGNORECASE
)

# ---------------------------
#  DEFEKTE CSS-LINK FIXES
# ---------------------------

# Muster erkennt ALLE kaputten Varianten wie:
# href="/css/base.css?v=""
# href="/css/base.css?v=""
# href="/css/base.css?v=""/>
BROKEN_CSS_PATTERN = re.compile(
    r'href\s*=\s*"([^"]+?)\.css[^"]*"',              # erfasst den Pfad bis .css
    re.IGNORECASE
)

def fix_broken_css_links(content: str) -> str:
    """
    Repariert CSS-Link-Tags aus folgendem Format:
    href="/css/base.css?v=<?php echo time(); ?>"" />
    """

    # 1. Entfernt den PHP-basierten Versionierungsparameter + die "" dahinter
    content = re.sub(
        r'\.css\?v=<\?php echo time\(\); \>""',
        r'.css"', 
        content
    )

    # 2. Falls ein href ohne korrekt schließendes Quote steht → reparieren
    content = re.sub(
        r'href="([^"]+\.css)"?"',
        r'href="\1"',
        content
    )

    # 3. Self-closing Tag fixen
    content = re.sub(
        r'href="([^"]+\.css)"\s*>',
        r'href="\1" />',
        content
    )

    return content




# ---------------------------
#  INCLUDE LOGIK
# ---------------------------

def resolve_includes(input_path: Path, include_dir: Path) -> str:
    raw = input_path.read_text(encoding="utf-8")

    category_stats = []

    def readable_category_name(filename: str) -> str:
        name = filename.replace(".html", "").replace("_", " ").title()
        return name

    def replace_include(match):
        filename = match.group(1)

        # Prüfen: nur Includes aus categories_output zählen
        is_card_include = filename.startswith("categories_output/")

        # Originalquelle für Kartenzahl
        orig_path = include_dir / "categories_output" / Path(filename).name

        # Include-Pfad für Demo-Version
        if is_card_include:
            demo_filename = filename.replace("categories_output/", "demo/")
        else:
            demo_filename = filename

        include_path = include_dir / demo_filename

        if not include_path.exists():
            print(f"⚠ WARNUNG: Include-Datei fehlt: {include_path}")
            return f"<!-- FEHLT: {filename} -->"

        include_html = include_path.read_text(encoding="utf-8")

        # --------------------------------------
        # NUR categories_output zählen & anzeigen
        # --------------------------------------
        if is_card_include:
            if orig_path.exists():
                src_html = orig_path.read_text(encoding="utf-8")
                card_count = src_html.count('class="card-content"')
            else:
                card_count = 0

            print(f"📄 Karten-Include: {include_path} (Karten: {card_count})")

            # Statistik für Tabelle sammeln
            category_stats.append({
                "filename": Path(filename).name,
                "category": readable_category_name(Path(filename).stem),
                "count": card_count
            })

            info_block = (
                f'<div class="card-count-box">'
                f'<span class="card-count-label">Karten verfügbar</span>'
                f'<span class="card-count-number">{card_count}</span>'
                f'</div>\n'
            )

            return info_block + include_html

        # --------------------------------------
        # Normales Include → NICHT zählen
        # --------------------------------------
        print(f"ℹ Normales Include ohne Kartenzählung: {filename}")
        return include_html


    # --------------------------------------
    # Includes ersetzen
    # --------------------------------------
    content = INCLUDE_PATTERN.sub(replace_include, raw)

    # PHP entfernen
    content = PHP_REMOVE_PATTERN.sub("", content)

    # CSS fixen
    content = fix_broken_css_links(content)

    # --------------------------------------
    # Tabelle nur einfügen, wenn Kategorien vorhanden
    # --------------------------------------
    if category_stats:
        category_stats_sorted = sorted(category_stats, key=lambda x: x["count"], reverse=True)

        table_html = [
            '<h3>Übersicht aller Kartensets</h3>',
            '<table class="card-overview">',
            '<tr><th>Kategorie</th><th>Datei</th><th>Anzahl Karten</th></tr>'
        ]

        for cat in category_stats_sorted:
            cname = cat["category"].lower()
            icon = CATEGORY_ICONS.get(cname, "")
            color = CATEGORY_COLORS.get(cname, "#666")

            badge = (
                f'<span class="card-badge" style="background:{color}">'
                f'{icon} {cat["category"]}'
                f'</span>'
            )

            table_html.append(
                f'<tr>'
                f'<td>{badge}</td>'
                f'<td>{cat["filename"]}</td>'
                f'<td>{cat["count"]}</td>'
                f'</tr>'
            )

        table_html.append("</table>")
        overview_block = "\n".join(table_html)

        # Tabelle in tab-anleitung einfügen
        content = re.sub(
            r'(<div\s+class="tab-content"\s+id="tab-anleitung"[^>]*>)(.*?)</div>',
            rf'\1\2\n\n{overview_block}</div>',
            content,
            flags=re.DOTALL
        )

    return content






# ---------------------------
#  HAUPTFUNKTION
# ---------------------------

def main():
    if len(sys.argv) != 3:
        print("NUTZUNG:")
        print("  python3 build_static_from_includes.py <inputfile.php> <webroot>")
        sys.exit(1)

    input_file = Path(sys.argv[1])
    webroot = Path(sys.argv[2])

    if not input_file.exists():
        print(f"❌ Datei nicht gefunden: {input_file}")
        sys.exit(1)

    if not webroot.exists():
        print(f"❌ Webroot existiert nicht: {webroot}")
        sys.exit(1)

    include_dir = webroot

    print(f"📁 Eingabedatei: {input_file}")
    print(f"🌐 Include-Verzeichnis: {include_dir}")

    content = resolve_includes(input_file, include_dir)

    output_file = input_file.with_name(input_file.stem + "_static.html")
    output_file.write_text(content, encoding="utf-8")

    print(f"✅ Fertig! Ausgabe: {output_file}")


if __name__ == "__main__":
    main()
