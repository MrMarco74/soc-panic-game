#!/usr/bin/env python3
import json
import html
import os
import re
import argparse
import sys

JSON_PATH = "cards_enhanced_balanced_v3_minified.json"

# Kategorien exakt wie im Dashboard
CATEGORIES = [
    "APT TARGETS",
    "APT TOOLS",
    "EVENT",
    "MANAGEMENT",
    "DEFENSE",
    "INSIDER",
    "BUG",
    "TOOL"
]

# CSS-Klassen wie in deinem base.css
CARD_CLASS_MAP = {
    "APT TARGETS": "card-apttarget",
    "APT TOOLS": "card-apttools",
    "EVENT": "card-event",
    "MANAGEMENT": "card-management",
    "DEFENSE": "card-soc",
    "INSIDER": "card-insider",
    "BUG": "card-apt",
    "TOOL": "card-tool"
}


# Dateinamen pro Kategorie
FILENAME_MAP = {
    "APT TARGETS": "apt_targets.html",
    "APT TOOLS": "apt_tools.html",
    "EVENT": "event.html",
    "MANAGEMENT": "management.html",
    "DEFENSE": "defense.html",
    "INSIDER": "insider.html",
    "BUG": "bug.html",
    "TOOL": "tools.html"
}



def load_cards(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data["cards"] if isinstance(data, dict) else data


def extract_circle_text(card) -> str:
    """
    Erzeugt den Text für den Punktekreis unten rechts.

    Logik:
    - APT TARGETS: Zahl aus dem Footer, z.B. "+5 Punkte * Stage" -> "+5"
    - Sonst:
        * positiver cost  -> "-X"  (SOC verliert Punkte)
        * negativer cost  -> "+X"  (SOC gewinnt Punkte)
        * cost == 0 oder None -> leer
    """
    cat = (card.get("category") or "").upper()
    cost = card.get("cost")
    footer = card.get("footer") or ""

    if cat == "APT TARGETS":
        m = re.search(r"([+-]?\d+)\s*Punkte", footer)
        if m:
            # Vorzeichen aus dem Text übernehmen (typisch "+5")
            return m.group(1)

    if isinstance(cost, (int, float)):
        val = int(cost)
        if val > 0:
            return f"-{val}"
        if val < 0:
            return f"+{abs(val)}"

    return ""



def card_to_html(card):
    cat_raw = card.get("category", "")
    cat = cat_raw.upper()
    css_class = CARD_CLASS_MAP.get(cat, "card")

    title = html.escape(card.get("title", ""))
    lines = card.get("text", []) or []
    body = "<br>".join(html.escape(str(l)) for l in lines)

    footer = html.escape(card.get("footer", ""))
    category_label = html.escape(cat)

    # --- ICON ---
    icon_file = card.get("icon") or ""
    icon_tag = ""
    if icon_file:
        icon_tag = (
            f'<img class="card-header-icon card-icon" '
            f'src="/icons/{html.escape(icon_file)}" '
            f'alt="{category_label} Icon">'
        )

    # --- COST BADGE ---
    cost = card.get("cost")
    if isinstance(cost, (int, float)):
        cost_badge = f'<div class="card-cost-badge">{html.escape(str(cost))}</div>'
    else:
        cost_badge = '<div class="card-cost-badge">–</div>'

    # --- HEADER-LINE (Option C) ---
    header_line = f"""
    <div class="card-header-line">
        {cost_badge}
        <div class="card-category-title">{category_label}</div>
        {icon_tag}
    </div>
    """

    # --- META BLOCK ---
    tool_class = card.get("tool_class")
    req_stage = card.get("requires_target_stage")
    synergy = card.get("synergy_with")
    dice = card.get("dice_effect")

    meta_chunks = []
    if tool_class:
        meta_chunks.append(f"<span>Class: {html.escape(str(tool_class))}</span>")
    if req_stage is not None:
        meta_chunks.append(f"<span>Stage ≥ {html.escape(str(req_stage))}</span>")
    if synergy:
        syn_text = ", ".join(html.escape(s) for s in synergy) if isinstance(synergy, list) else html.escape(str(synergy))
        meta_chunks.append(f"<span>Synergy: {syn_text}</span>")

    meta_block = (
        '<div class="card-meta">' + "".join(meta_chunks) + '</div>'
        if meta_chunks else ""
    )

    # --- DICE EFFECTS (klare, einsteigerfreundliche Version) ---
    dice_detail_block = ""
    dice = card.get("dice_effect")

    if dice:
        # Zahlen extrahieren aus JSON
        d1 = html.escape(dice.get("on_1", "-2 SOC"))
        dn = html.escape(dice.get("on_normal", "Normal"))
        d6 = html.escape(dice.get("on_6", "+Bonus"))

        # Neue Formulierungen (einheitlich & lesbar)
        dice_detail_block = f"""
        <div class="card-dice-flex">
            <div class="dice-icon">🎲</div>
            <div class="dice-lines">
                <div>1: SOC –2 Punkte</div>
                <div>2–5: Nichts</div>
                <div>6: Bonus +6 Punkte</div>
            </div>
        </div>
        """

    # ---- CLEAN RETURN: no effects ----
    return f"""
    <div class="card {css_class}">
        <div class="card-content">
            {header_line}
            <h3 class="card-title">{title}</h3>
            <p class="card-body">{body}</p>
            {dice_detail_block}
            {meta_block}
        </div>
        <div class="card-bottom-row">
            <span class="card-footer-text">{footer}</span>
        </div>
    </div>
    """




def generate_category_files(cards, output_dir):
    os.makedirs(output_dir, exist_ok=True)

    # Karten gruppieren
    grouped = {cat: [] for cat in CATEGORIES}
    for card in cards:
        cat = (card.get("category") or "").upper()
        if cat in grouped:
            grouped[cat].append(card)

    # Ein File pro Kategorie erzeugen
    for cat in CATEGORIES:
        filename = FILENAME_MAP[cat]
        filepath = os.path.join(output_dir, filename)

        if not grouped[cat]:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(f"<!-- No cards for category {cat} -->")
            continue

        cards_html = "\n".join(card_to_html(c) for c in grouped[cat])

        final_html = f"""<!-- Category: {cat} -->
                        <div class="card-grid">
                        {cards_html}
                        </div>
                        """

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(final_html)

        print(f"✓ Datei erzeugt: {filepath}")

# ------------------------------------------------------------
#                CYREM STATIC GENERATION PART
# ------------------------------------------------------------

CYREM_JSON = "cyrem_trainings.json"


def load_cyrem_trainings(path=CYREM_JSON):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def cyrem_card_to_html(entry):
    """
    CYREM-Karte in der Übersicht – klickbar.
    Token wird NICHT in Python gesetzt, sondern in PHP (Variable $token).
    Link enthält:
      - nfc (PHP)
      - scenario
      - tab=tab-cyrem-detail   → führt direkt zur Detailansicht
    """

    title = html.escape(entry.get("title", ""))
    scenario = entry.get("scenario", [])
    short = html.escape(scenario[0]) if scenario else ""

    scenario_id = html.escape(entry.get("id", ""))

    # PHP setzt den Token dynamisch – Python lässt Platzhalter stehen
    url = (
        f"https://soc-panic.de/login?"
        f"nfc=<?php echo $token; ?>"
        f"&scenario={scenario_id}"
        f"&tab=tab-cyrem-detail"
    )

    return f"""
    <a href="{url}" class="cyrem-clickable-card">
        <div class="card card-cyrem">
            <div class="card-content">
                <h3 class="card-title">{title}</h3>
                <p class="card-body">{short}</p>
            </div>
            <div class="card-bottom-row">
                <span class="card-footer-text">CYREM Training</span>
            </div>
        </div>
    </a>
    """



def cyrem_detail_to_html(entry):
    """Vollständige Detail-Seite pro Training"""
    title = html.escape(entry.get("title", ""))

    def block(label, items):
        if not items:
            return ""
        html_items = "".join(f"<li>{html.escape(i)}</li>" for i in items)
        return f"<h3>{label}</h3><ul>{html_items}</ul>"

    return f"""
    <div class="cyrem-detail">
        <h2>{title}</h2>

        {block("📌 Szenario", entry.get("scenario"))}
        {block("🎯 Lernziele", entry.get("learning_goals"))}
        {block("🛠 Teamaktionen", entry.get("team_actions"))}
        {block("🎭 Moderator-Aktionen", entry.get("moderator_actions"))}
        {block("💥 Injects", entry.get("injects"))}
        {block("🧭 Bewertung", entry.get("evaluation"))}
    </div>
    """


def generate_cyrem_overview(entries, output_dir):
    """Erzeugt cyrem_overview.html"""
    os.makedirs(output_dir, exist_ok=True)

    html_cards = "\n".join(cyrem_card_to_html(e) for e in entries)

    output = f"""
<!-- CYREM OVERVIEW -->
<div class="card-grid">
{html_cards}
</div>
"""

    out_path = os.path.join(output_dir, "cyrem_overview.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(output)

    print(f"✓ CYREM Übersicht erzeugt: {out_path}")


def generate_cyrem_detail_pages(entries, output_dir):
    """Eine HTML-Datei pro Training"""
    os.makedirs(output_dir, exist_ok=True)

    for entry in entries:
        eid = entry.get("id", "unknown")
        safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", eid)

        html_block = cyrem_detail_to_html(entry)
        out_path = os.path.join(output_dir, f"cyrem_detail_{safe_id}.html")

        with open(out_path, "w", encoding="utf-8") as f:
            f.write(html_block)

        print(f"✓ Detail: {out_path}")


def main():
    parser = argparse.ArgumentParser(description="Generate web files for SOC-PANIC.")
    parser.add_argument("-p", "--path", default=JSON_PATH, help="Path to input JSON file (default: %(default)s)")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose output")
    parser.add_argument("-t", "--test", action="store_true", help="Run in test mode (no file generation or dummy output)")
    parser.add_argument("-o", "--output", default="categories_output", help="Output directory (default: %(default)s)")

    # If no arguments provided, show help
    if len(sys.argv) == 1:
        parser.print_help(sys.stderr)
        sys.exit(1)

    args = parser.parse_args()

    # Apply arguments
    input_path = args.path
    output_dir = args.output
    verbose = args.verbose
    test_mode = args.test

    if verbose:
        print(f"Input path: {input_path}")
        print(f"Output directory: {output_dir}")
        print(f"Test mode: {test_mode}")

    if test_mode:
        print("Test mode enabled. Skipping file generation (or performing dry-run).")
        # In a real test mode, you might verify input existence but not write
        if not os.path.exists(input_path):
             print(f"Warning: Input file {input_path} does not exist.")
        return

    # Ensure output directory exists
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    # Normale SOC-PANIC Karten
    if os.path.exists(input_path):
        cards = load_cards(input_path)
        generate_category_files(cards, output_dir)
        print("✓ SOC-PANIC Kategorien erzeugt\n")
    else:
        print(f"Error: Input file '{input_path}' not found.")
        sys.exit(1)

    # CYREM Trainings
    # Assuming CYREM JSON is still hardcoded or relative, or we should use args.path? 
    # The prompt implies -p is for "Path which we will scan through later on".
    # For now, I'll keep CYREM_JSON as is, unless the user wants to override that too.
    # But since the user said "-p as for Path, which we will scan through later on", likely for the main cards.
    
    if os.path.exists(CYREM_JSON):
        cyrem = load_cyrem_trainings(CYREM_JSON)
        generate_cyrem_overview(cyrem, output_dir)
        generate_cyrem_detail_pages(cyrem, output_dir)
        print(f"\n✓ CYREM Trainings vollständig erzeugt unter: {output_dir}/")
    else:
        if verbose:
            print(f"Warning: CYREM file '{CYREM_JSON}' not found. Skipping CYREM generation.")


if __name__ == "__main__":
    main()
