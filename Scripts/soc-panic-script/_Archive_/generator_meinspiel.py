#!/usr/bin/env python3
"""
SOC-PANIC Card Generator – final fixed version (2025-12)

- Nimmt cards_enhanced_balanced_v3_minified.json
- Rendert jede Karte als einzelnes JPG
- Format für meinspiel.de: 59x91mm, 1200dpi, 3mm Beschnitt
- Kein Walrus-Operator, kompatibel mit Pillow >= 10
"""

import json
from pathlib import Path
from typing import List, Tuple
from PIL import Image, ImageDraw, ImageFont


# -----------------------------------------------------------------------------
# Pfade
# -----------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
JSON_PATH = BASE_DIR / "cards_enhanced_balanced_v3_minified.json"
GFX_DIR   = BASE_DIR
OUT_DIR   = BASE_DIR / "out_cards_meinspiel"
OUT_DIR.mkdir(exist_ok=True)


# -----------------------------------------------------------------------------
# Druck-Spezifikationen (meinspiel.de)
# -----------------------------------------------------------------------------

# Ziel: 1200 dpi (4x 300 dpi)
DPI = 1200
BASE_DPI = 300
SCALE = DPI // BASE_DPI      # 4

# Angaben von meinspiel.de für 59x91 mm:
DOC_W_300, DOC_H_300 = 768, 1146      # Dokumentgröße inkl. Beschnitt (300 dpi)
END_W_300, END_H_300 = 697, 1075      # Endformat
SAFE_W_300, SAFE_H_300 = 603, 981     # Sicherheitsbereich

# Hochskaliert auf 1200 dpi:
DOC_W, DOC_H = DOC_W_300 * SCALE, DOC_H_300 * SCALE
END_W, END_H = END_W_300 * SCALE, END_H_300 * SCALE
SAFE_W, SAFE_H = SAFE_W_300 * SCALE, SAFE_H_300 * SCALE

BLEED_X = (DOC_W - END_W) // 2
BLEED_Y = (DOC_H - END_H) // 2

SAFE_MARGIN_X = (END_W - SAFE_W) // 2
SAFE_MARGIN_Y = (END_H - SAFE_H) // 2


# -----------------------------------------------------------------------------
# Fonts + Farben
# -----------------------------------------------------------------------------

FONT_HEADER = GFX_DIR / "fonts" / "Coolvetica Hv Comp.otf"
FONT_BODY   = GFX_DIR / "fonts" / "Coolvetica Rg.otf"

# Mapping Icons
ICON_MAP = {
    "apttarget.png": "images/apt_targets.png",
    "apttool.png":   "images/apt_tools.png",
    "event.png":     "images/event.png",
    "defense.png":   "images/defense.png",
    "management.png":"images/management.png",
    "tool.png":      "images/tool.png",
    "insider.png":   "images/bug.png",
}

# Farben pro Kategorie
CATEGORY_COLORS = {
    "APT TARGETS":  (35, 35, 70),
    "APT TOOLS":    (40, 20, 60),
    "EVENT":        (60, 25, 10),
    "DEFENSE":      (10, 50, 35),
    "MANAGEMENT":   (70, 50, 10),
    "INSIDER":      (70, 15, 15),
    "TOOL":         (35, 35, 35),
}

TEXT_COLOR = (240, 240, 240)
HEADER_TEXT_COLOR = (255, 255, 255)
FOOTER_TEXT_COLOR = (230, 230, 230)


# -----------------------------------------------------------------------------
# Hilfsfunktionen
# -----------------------------------------------------------------------------

def load_cards() -> List[dict]:
    with JSON_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(str(path), size)
    except Exception:
        print(f"⚠️  Font konnte nicht geladen werden: {path} – Fallback-Systemfont")
        return ImageFont.load_default()


def textsize(draw: ImageDraw.ImageDraw, text: str, font) -> Tuple[int, int]:
    """Kompatibel mit Pillow >= 10, ersetzt draw.textsize()."""
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def get_icon_image(card: dict) -> Image.Image | None:
    icon_name = card.get("icon")
    if not icon_name:
        return None

    mapped = ICON_MAP.get(icon_name)
    if not mapped:
        return None

    icon_path = GFX_DIR / mapped
    if not icon_path.exists():
        print(f"⚠️ Icon nicht gefunden: {icon_path}")
        return None

    return Image.open(icon_path).convert("RGBA")


def draw_text_wrapped(draw, text: str, font, box, fill, line_spacing=4):
    """Ein einfacher Word-Wrap für linkbündigen Text."""
    x0, y0, x1, y1 = box
    max_width = x1 - x0

    words = text.split()
    lines = []
    curr = ""

    for w in words:
        test = (curr + " " + w).strip()
        w_, _ = textsize(draw, test, font)
        if w_ <= max_width:
            curr = test
        else:
            if curr:
                lines.append(curr)
            curr = w

    if curr:
        lines.append(curr)

    y = y0
    for line in lines:
        w_, h_ = textsize(draw, line, font)
        if y + h_ > y1:
            break
        draw.text((x0, y), line, font=font, fill=fill)
        y += h_ + line_spacing


# -----------------------------------------------------------------------------
# Rendering einer einzelnen Karte
# -----------------------------------------------------------------------------

def render_card(card: dict, index: int):

    # Canvas
    img = Image.new("RGB", (DOC_W, DOC_H), (20, 20, 25))
    draw = ImageDraw.Draw(img)

    category = card.get("category", "").upper()
    cat_color = CATEGORY_COLORS.get(category, (40, 40, 40))

    # Endformat-Rechteck
    ROUND_RADIUS = int(5 * SCALE)

    end_left = BLEED_X
    end_top = BLEED_Y
    end_right = end_left + END_W
    end_bottom = end_top + END_H

    draw.rounded_rectangle(
        [end_left, end_top, end_right, end_bottom],
        radius=ROUND_RADIUS,
        fill=cat_color,
    )

    # Sicherheitsbereich
    safe_left = end_left + SAFE_MARGIN_X
    safe_top = end_top + SAFE_MARGIN_Y
    safe_right = end_right - SAFE_MARGIN_X
    safe_bottom = end_bottom - SAFE_MARGIN_Y

    draw.rounded_rectangle(
        [safe_left, safe_top, safe_right, safe_bottom],
        radius=ROUND_RADIUS - int(1.5 * SCALE),
        outline=(0, 0, 0),
        width=max(2, SCALE),
    )

    # Fonts (DPI-skaliert)
    font_cat   = load_font(FONT_HEADER, size=int(32 * SCALE / 4))
    font_title = load_font(FONT_HEADER, size=int(42 * SCALE / 4))
    font_body  = load_font(FONT_BODY, size=int(26 * SCALE / 4))
    font_footer= load_font(FONT_BODY, size=int(22 * SCALE / 4))

    # Layoutbereiche
    header_height = int((safe_bottom - safe_top) * 0.12)
    footer_height = int((safe_bottom - safe_top) * 0.18)

    # ---------------- HEADER ----------------
    header_box = (safe_left, safe_top, safe_right, safe_top + header_height)
    draw.rectangle(header_box, fill=(0, 0, 0, 100))

    # Cost
    cost = card.get("cost")
    cost_text = "–" if cost is None else str(cost)

    cost_w, cost_h = textsize(draw, cost_text, font_cat)
    pad = int(8 * SCALE / 4)

    cost_box = [
        safe_left,
        safe_top + (header_height - cost_h) // 2 - pad,
        safe_left + cost_w + pad * 2,
        safe_top + (header_height + cost_h) // 2 + pad,
    ]
    draw.rounded_rectangle(cost_box, radius=int(6 * SCALE / 4), fill=(0, 0, 0))
    draw.text((cost_box[0] + pad, cost_box[1] + pad), cost_text, font=font_cat, fill=HEADER_TEXT_COLOR)

    # Category zentriert
    cat_text = category
    cat_w, cat_h = textsize(draw, cat_text, font_cat)
    cat_x = safe_left + (safe_right - safe_left - cat_w) // 2
    cat_y = safe_top + (header_height - cat_h) // 2
    draw.text((cat_x, cat_y), cat_text, font=font_cat, fill=HEADER_TEXT_COLOR)

    # Icon rechts
    icon_img = get_icon_image(card)
    if icon_img is not None:
        max_h = int(header_height * 0.8)
        ratio = max_h / icon_img.height
        new_w, new_h = int(icon_img.width * ratio), int(icon_img.height * ratio)
        icon_resized = icon_img.resize((new_w, new_h), Image.LANCZOS)
        icon_x = safe_right - new_w
        icon_y = safe_top + (header_height - new_h) // 2
        img.paste(icon_resized, (icon_x, icon_y), icon_resized)

    # ---------------- TITLE ----------------
    title = card.get("title", "")
    title_w, title_h = textsize(draw, title, font_title)
    title_x = safe_left + (safe_right - safe_left - title_w) // 2
    title_y = safe_top + header_height + int(14 * SCALE / 4)
    draw.text((title_x, title_y), title, font=font_title, fill=TEXT_COLOR)

    # ---------------- BODY ----------------
    body_top = title_y + title_h + int(20 * SCALE / 4)
    body_bottom = safe_bottom - footer_height - int(20 * SCALE / 4)

    text_lines = card.get("text") or []
    body_text = "\n".join(text_lines)

    body_box = (
        safe_left + int(20 * SCALE / 4),
        body_top,
        safe_right - int(20 * SCALE / 4),
        body_bottom
    )

    for block in body_text.split("\n"):
        draw_text_wrapped(draw, block, font_body, body_box, TEXT_COLOR, line_spacing=10)
        # etwas zusätzlichen Zeilenabstand zwischen Absätzen:
        body_box = (body_box[0], body_box[1] + int(40 * SCALE / 4), body_box[2], body_box[3])

    # ---------------- FOOTER ----------------
    footer_box = (
        safe_left + int(20 * SCALE / 4),
        safe_bottom - footer_height,
        safe_right - int(20 * SCALE / 4),
        safe_bottom
    )

    footer_text = card.get("footer") or ""

    # Trennlinie
    draw.line([(footer_box[0], footer_box[1]), (footer_box[2], footer_box[1])], fill=(200, 200, 200), width=max(2, SCALE))

    draw_text_wrapped(draw, footer_text, font_footer, footer_box, FOOTER_TEXT_COLOR, line_spacing=8)

    # ---------------- SAVE ----------------
    out_path = OUT_DIR / f"{index:03d}_{card.get('id','card')}.jpg"
    img.save(out_path, format="JPEG", quality=100, subsampling=0, dpi=(DPI, DPI))

    print(f"✅ Generiert: {out_path}")


# -----------------------------------------------------------------------------
# MAIN
# -----------------------------------------------------------------------------

def main():
    cards = load_cards()
    print(f"Lade {len(cards)} Karten …")

    for idx, card in enumerate(cards, start=1):
        render_card(card, idx)

    print("\n🎉 Fertig! Alle Karten in:", OUT_DIR)


if __name__ == "__main__":
    main()
