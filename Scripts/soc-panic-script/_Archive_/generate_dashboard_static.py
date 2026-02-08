#!/usr/bin/env python3
import json
import html

JSON_PATH = "cards_enhanced.json"

# Tabzuordnung wie im Dashboard
TAB_MAPPING = {
    "APT TARGETS": "tab-apttarget",
    "APT TOOLS": "tab-apttools",
    "TOOL": "tab-tool",
    "DEFENSE": "tab-soc",
    "EVENT": "tab-event",
    "MANAGEMENT": "tab-management",
    "INSIDER": "tab-insider",
    "BUG": "tab-apt",
}

# CSS-Klassen für Karten
CARD_CLASS_MAP = {
    "APT TARGETS": "card-apttarget",
    "APT TOOLS": "card-apttools",
    "TOOL": "card-tool",
    "DEFENSE": "card-soc",
    "EVENT": "card-event",
    "MANAGEMENT": "card-management",
    "INSIDER": "card-insider",
    "BUG": "card-apt",
}

def load_cards(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data["cards"] if isinstance(data, dict) else data


def card_to_html(card):
    title = html.escape(card.get("title", ""))
    lines = card.get("text", [])
    footer = html.escape(card.get("footer", ""))

    # Bestimme Kartentyp → CSS Klasse
    cat = card.get("category", "").upper()
    css_class = CARD_CLASS_MAP.get(cat, "card")

    # Textblöcke als <p>
    body = "<br>".join(html.escape(l) for l in lines)

    return f"""
    <div class="card {css_class}">
        <div class="card-content">
            <h3>{title}</h3>
            <p>{body}</p>
        </div>
        <div class="card-footer">{footer}</div>
    </div>
    """


def build_dashboard_html(cards):
    """Erzeugt fertigen Block für dashboard.php — statisch, HTML-only."""
    output = {}

    # Tabs initialisieren
    for tab in TAB_MAPPING.values():
        output[tab] = []

    # Karten zu Tabs gruppieren
    for c in cards:
        cat = c.get("category", "").upper()
        tab = TAB_MAPPING.get(cat)
        if tab:
            output[tab].append(card_to_html(c))

    # Jede Kategorie in <div class="card-grid"> einwickeln
    final_html = {}
    for tab, items in output.items():
        html_block = "<div class='card-grid'>\n" + "\n".join(items) + "\n</div>"
        final_html[tab] = html_block

    return final_html


def main():
    cards = load_cards(JSON_PATH)
    sections = build_dashboard_html(cards)

    # Ausgabe-Datei
    out_path = "dashboard_static_sections.html"
    with open(out_path, "w", encoding="utf-8") as f:
        for tab, html_code in sections.items():
            f.write(f"<!-- {tab} -->\n")
            f.write(html_code)
            f.write("\n\n")

    print("✓ Fertig! Datei erzeugt:", out_path)
    print("→ Kopiere die erzeugten Sektionen in deine dashboard.php")


if __name__ == "__main__":
    main()
