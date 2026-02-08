#!/usr/bin/env python3
import sys
import re
from pathlib import Path

# ----------------------------------------------------------
# INCLUDE-PHP ERKENNEN
# ----------------------------------------------------------
INCLUDE_PATTERN = re.compile(
    r'<\?php\s+include\s+"([^"]+)"\s*;\s*\?>',
    re.IGNORECASE
)

PHP_REMOVE_PATTERN = re.compile(
    r'<\?(php|=)?[\s\S]*?\?>',
    re.IGNORECASE
)

# ----------------------------------------------------------
# CATEGORY ICONS + COLORS
# ----------------------------------------------------------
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

# ----------------------------------------------------------
# CSS FIX
# ----------------------------------------------------------
def fix_broken_css_links(content: str) -> str:
    # alles hinter .css entfernen (z.B. ?v="")
    return re.sub(
        r'href="([^"]+?\.css)[^"]*"',
        r'href="\1"',
        content
    )

# ----------------------------------------------------------
# INCLUDE HANDLING
# ----------------------------------------------------------
def resolve_includes(input_path: Path, include_dir: Path) -> str:
    raw = input_path.read_text(encoding="utf-8")
    category_stats = []

    def readable_category_name(name: str) -> str:
        return name.replace(".html", "").replace("_", " ").title()

    def replace_include(match):
        filename = match.group(1)

       # ------------------------------------------------------
        # Normale Kartensets
        # ------------------------------------------------------
        is_card_include = filename.startswith("categories_output/")
        source_html_path = include_dir / "categories_output" / Path(filename).name

        if is_card_include:
            include_path = include_dir / "demo" / Path(filename).name
        else:
            include_path = include_dir / filename

        if not include_path.exists():
            return f"<!-- FEHLT: {filename} -->"

        include_html = include_path.read_text(encoding="utf-8")

        if is_card_include:
            # Karten zählen
            if source_html_path.exists():
                card_count = source_html_path.read_text(encoding="utf-8").count('class="card-content"')
            else:
                card_count = 0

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

        return include_html

    # ------------------------------------------------------
    # Includes auflösen
    # ------------------------------------------------------
    content = INCLUDE_PATTERN.sub(replace_include, raw)

    # PHP entfernen
    content = PHP_REMOVE_PATTERN.sub("", content)

    # CSS reparieren
    content = fix_broken_css_links(content)

    # ------------------------------------------------------
    # CYREM: Links in klickbare statische Blöcke verwandeln
    # ------------------------------------------------------
    content = re.sub(
        r'<a\s+href="[^"]*scenario=([^"&]+)[^"]*"\s+class="cyrem-clickable-card"',
        r'<div class="cyrem-clickable-card" data-scenario="\1"',
        content
    )

    # ------------------------------------------------------
    # ANLEITUNG: Kartentabelle über einen festen Marker einfügen
    # ------------------------------------------------------
    if category_stats:
        category_stats_sorted = sorted(category_stats, key=lambda x: x["count"], reverse=True)

        table_html = [
            '<h3>Übersicht aller Kartensets</h3>',
            '<table class="card-overview">',
            '<tr><th>Kategorie</th><th>Anzahl Karten</th></tr>'
        ]

        for cat in category_stats_sorted:
            cname = cat["category"].lower()
            icon = CATEGORY_ICONS.get(cname, "")
            color = CATEGORY_COLORS.get(cname, "#666")
            badge = f'<span class="card-badge" style="background:{color}">{icon} {cat["category"]}</span>'

            table_html.append(
                f'<tr><td>{badge}</td><td style="text-align:center;">{cat["count"]}</td></tr>'
            )

        table_html.append("</table>")
        table_block = "\n".join(table_html)

        # an fester Stelle im HTML einfügen
        content = content.replace("<!-- INSERT_CARD_TABLE -->", table_block)

    # ------------------------------------------------------
    # CYREM – nur jeweils EINE Karte pro Subkategorie einbinden
    # ------------------------------------------------------
    cyrem_dir = include_dir / "categories_output"
    cyrem_files = sorted(cyrem_dir.glob("cyrem_detail_*.html"))

    chosen_blocks = []  # Sammelstelle für die beiden gewählten Inhalte

    # Subkategorien definieren
    subcats = {
        "simple": "cyrem_training_simple_",
        "complex": "cyrem_training_complex_"
    }

    for key, prefix in subcats.items():
        # alle Dateien dieser Subkategorie
        matches = [f for f in cyrem_files if f.stem.startswith("cyrem_detail_" + prefix)]

        if not matches:
            continue

        # alphabetisch sortieren
        matches.sort(key=lambda x: x.stem)

        # erste Datei wählen
        first_file = matches[0]
        scenario_name = first_file.stem.replace("cyrem_detail_", "")

        html = first_file.read_text(encoding="utf-8")

        chosen_blocks.append(
            f'<div class="cyrem-detail-block" id="{scenario_name}">\n'
            f'<a href="#tab-cyrem-overview" class="back-btn">← Zur Übersicht</a>\n'
            f'{html}\n'
            f'</div>'
        )

    # fertigen Block zusammenbauen
    final_cyrem_html = "\n\n".join(chosen_blocks)

    # in tab-cyrem-detail einsetzen
    content = re.sub(
        r'(<div\s+id="tab-cyrem-detail"[^>]*>)',
        r'\1\n' + final_cyrem_html + "\n",
        content
    )

    return content

# ----------------------------------------------------------
# MAIN
# ----------------------------------------------------------
def main():
    if len(sys.argv) not in (3, 4):
        print("NUTZUNG:")
        print("  python3 build_static_demo.py <inputfile.php> <webroot> [outputdir]")
        sys.exit(1)

    input_file = Path(sys.argv[1])
    webroot = Path(sys.argv[2])

    if not input_file.exists():
        print(f"❌ Datei nicht gefunden: {input_file}")
        sys.exit(1)

    if not webroot.exists():
        print(f"❌ Webroot existiert nicht: {webroot}")
        sys.exit(1)

    # Ausgabeordner bestimmen
    if len(sys.argv) == 4:
        output_dir = Path(sys.argv[3])
        output_dir.mkdir(parents=True, exist_ok=True)
    else:
        output_dir = input_file.parent

    output_file = output_dir / (input_file.stem + "_static.html")

    # Includes auflösen
    content = resolve_includes(input_file, webroot)

    # ------------------------------------------------------
    # CYREM-JS einbetten
    # ------------------------------------------------------
    cyrem_js = """
<script>
document.addEventListener("DOMContentLoaded", () => {

    const detailTab = document.getElementById("tab-cyrem-detail");

    function activate(tabId) {
        document.querySelectorAll(".tab-content")
            .forEach(t => t.classList.toggle("active", t.id === tabId));

        document.querySelectorAll(".tab-btn")
            .forEach(b => b.classList.toggle("active", b.dataset.tab === tabId));
    }

    function showScenario(id) {
        const detailBlock = document.getElementById(id);
        if (!detailBlock) {
            detailTab.innerHTML = "<p>Unbekanntes Training.</p>";
            activate("tab-cyrem-detail");
            return;
        }

        detailTab.innerHTML =
            '<a href="#tab-cyrem-overview" class="back-btn">← Zur Übersicht</a>' +
            detailBlock.innerHTML;

        activate("tab-cyrem-detail");
    }

    document.querySelectorAll(".cyrem-clickable-card")
        .forEach(card => {
            card.addEventListener("click", () => {
                const scenario = card.dataset.scenario;
                showScenario(scenario);
            });
        });

});
</script>
"""

    if "</body>" in content:
        content = content.replace("</body>", cyrem_js + "\n</body>")
    else:
        content += cyrem_js

    # Datei schreiben
    output_file.write_text(content, encoding="utf-8")
    print(f"✅ Fertig! Ausgabe erzeugt: {output_file}")


if __name__ == "__main__":
    main()
