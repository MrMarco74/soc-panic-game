#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

# --------------------------------------------------------
# Konfiguration
# --------------------------------------------------------

DPI = 1200
WIDTH_MM = 59
HEIGHT_MM = 91

PX_WIDTH = int(WIDTH_MM / 25.4 * DPI)
PX_HEIGHT = int(HEIGHT_MM / 25.4 * DPI)

# Basis-Pfade
GFX_PATH = Path("gfx/")
BACKGROUND_IMAGE = GFX_PATH / "card_background.png"
FONT_PATH = GFX_PATH / "fonts" / "Coolvetica Rg.otf"
ICON_PATH = GFX_PATH / "icons/"

# Rahmen-Einstellungen
FRAME_WIDTH = 12
CORNER_RADIUS = 40

# CATEGORY → Rahmenfarbe
FRAME_COLORS = {
    "EVENT":      "#34b9c5",
    "SOC":        "#6bcf63",
    "APT":        "#ff0000",
    "APT TARGETS": "#f45b5b",
    "APTTOOLS":   "#ff0000",
    "TOOL":       "#1a1aff",
    "MANAGEMENT": "#9ef014",
    "INSIDER":    "#f2c94c"
}

# CATEGORY → ICON-Dateiname
CATEGORY_ICONS = {
    "EVENT":       "event.png",
    "SOC":         "soc.png",
    "APT":         "apt.png",          # falls allgemeine APT-Karte
    "APT TARGETS": "apttarget.png",
    "APTTOOLS":    "apttool.png",
    "TOOL":        "tool.png",
    "MANAGEMENT":  "management.png",
    "INSIDER":     "insider.png",
    "DEFENSE":     "defense.png"
}

BACKSIDE_FILES = {
    "EVENT":       "event.png",
    "SOC":         "soc.png",
    "APT":         "apt.png",
    "APT TARGETS": "apttarget.png",
    "APTTOOLS":    "apttools.png",
    "TOOL":        "tool.png",
    "MANAGEMENT":  "management.png",
    "INSIDER":     "insider.png",
}

DICE_FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
DICE_ICON_PATH = GFX_PATH / "icons" / "dice.png"

# --------------------------------------------------------
# Hilfsfunktionen
# --------------------------------------------------------

def load_json(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def create_rounded_mask(width, height, radius, border):
    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle(
        [border, border, width - border, height - border],
        radius=radius,
        fill=255
    )
    return mask


def normalize_category(raw_category):
    """
    Wandelt beliebige Schreibweisen aus dem JSON
    in unsere internen Kategorie-Keys um.
    """

    lookup = {
        "APT TOOLS": "APTTOOLS",
        "APT TARGETS": "APT TARGETS",
        "EVENT": "EVENT",
        "SOC": "SOC",
        "TOOL": "TOOL",
        "MANAGEMENT": "MANAGEMENT",
        "INSIDER": "INSIDER",
        "DEFENSE": "DEFENSE"
    }

    raw = raw_category.strip().upper()

    return lookup.get(raw, raw)


def draw_frame(draw, width, height, radius, border, color):
    draw.rounded_rectangle(
        [border/2, border/2, width - border/2, height - border/2],
        radius=radius,
        outline=color,
        width=border
    )


# --------------------------------------------------------
# NEU: Icon Rendern
# --------------------------------------------------------

def render_category_icon(base_img, category):
    category = category.upper()
    icon_file = CATEGORY_ICONS.get(category)

    if not icon_file:
        print(f"⚠ Kein Icon für CATEGORY '{category}' definiert.")
        return base_img

    icon_path = ICON_PATH / icon_file
    if not icon_path.exists():
        print(f"⚠ Icon-Datei nicht gefunden: {icon_path}")
        return base_img

    icon = Image.open(icon_path).convert("RGBA")

    # Icon skalieren – etwa 10% der Kartenbreite
    target_w = int(PX_WIDTH * 0.12)
    ratio = target_w / icon.width
    icon = icon.resize((target_w, int(icon.height * ratio)), Image.LANCZOS)

    # Position: oben rechts (innerhalb des Rahmens)
    margin = FRAME_WIDTH + 20
    pos = (PX_WIDTH - icon.width - margin, margin)

    base_img.alpha_composite(icon, pos)
    return base_img



def render_cost_circle(base_img, cost_value):
    if cost_value is None:
        return base_img

    draw = ImageDraw.Draw(base_img)

    # Kreisgröße
    diameter = int(PX_WIDTH * 0.12)
    radius = diameter // 2

    # Position
    margin = FRAME_WIDTH + 25
    center_x = margin + radius
    center_y = margin + radius

    outline_color = (255, 255, 255, 230)
    text_color = (255, 255, 255, 255)

    # Ring zeichnen
    draw.ellipse(
        [
            center_x - radius,
            center_y - radius,
            center_x + radius,
            center_y + radius
        ],
        fill=None,
        outline=outline_color,
        width=4
    )

    # Text
    text = f"-{cost_value}" if cost_value > 0 else str(cost_value)

    font_size = int(diameter * 0.60)
    font = ImageFont.truetype(str(FONT_PATH), font_size)

    # BBox
    bbox = font.getbbox(text)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]

    # ZENTRIERUNG:
    # horizontale = korrekt mathematisch
    text_x = center_x - tw / 2 - bbox[0] / 2

    # vertikale:
    # 1) mathematische mitte
    # 2) + optische Korrektur (10 % von font_size)
    optical_offset = font_size * -0.2
    text_y = center_y - th / 2 - bbox[1] / 2 + optical_offset

    draw.text((text_x, text_y), text, fill=text_color, font=font)

    return base_img



def measure_text(text, font):
    """
    Liefert Textbreite und Texthöhe zurück und ist kompatibel 
    mit Pillow 9.x und 10.x+.
    """
    try:
        # Pillow 10+ (empfohlen)
        bbox = font.getbbox(text)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        return tw, th
    except Exception:
        # Fallback (ältere Pillow-Versionen)
        mask = font.getmask(text)
        return mask.size



def wrap_text(text, font, max_width):
    """
    Bricht Text so um, dass er nicht breiter als max_width wird.
    Liefert eine Liste von Zeilen zurück.
    """
    words = text.split(" ")
    lines = []
    current = ""

    for word in words:
        test = current + (" " if current else "") + word
        tw, _ = measure_text(test, font)

        if tw <= max_width:
            current = test
        else:
            lines.append(current)
            current = word

    if current:
        lines.append(current)

    return lines




def render_category_header(base_img, category):
    draw = ImageDraw.Draw(base_img)

    # KLEINER als vorher
    font_size = int(PX_HEIGHT * 0.035)
    font = ImageFont.truetype(str(FONT_PATH), font_size)

    text = category.upper()

    bbox = font.getbbox(text)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]

    top_margin = FRAME_WIDTH + 35   # etwas näher an den oberen Rand
    text_x = (PX_WIDTH - tw) / 2
    text_y = top_margin

    draw.text((text_x, text_y), text, fill=(255, 255, 255, 200), font=font)

    return base_img



def render_title(base_img, title_text):
    draw = ImageDraw.Draw(base_img)

    font_size = int(PX_HEIGHT * 0.085)
    font = ImageFont.truetype(str(FONT_PATH), font_size)

    left_margin  = FRAME_WIDTH + 40
    right_margin = FRAME_WIDTH + 40
    max_width = PX_WIDTH - left_margin - right_margin

    lines = wrap_text(title_text, font, max_width)

    start_y = FRAME_WIDTH + 115
    y = start_y

    line_spacing = int(font_size * 0.95)

    for line in lines:
        tw, th = measure_text(line, font)
        x = (PX_WIDTH - tw) / 2
        draw.text((x, y), line, fill=(255, 255, 255, 255), font=font)
        y += line_spacing

    total_height = y - start_y
    return base_img, (start_y, total_height)



def layout_textblock(lines, font, max_width):
    """
    Bricht jede Zeile so um, dass sie in max_width passt.
    Gibt eine Liste finaler Zeilen zurück.
    """
    final_lines = []
    for line in lines:
        wrapped = wrap_text(line, font, max_width)
        final_lines.extend(wrapped)
    return final_lines



def render_stage_textblock(base_img, card_data, frame_color, title_bounds):
    draw = ImageDraw.Draw(base_img)

    # Titelposition & -höhe
    title_start, title_height = title_bounds
    title_bottom = title_start + title_height

    # Dynamischer Startpunkt
    container_top = title_bottom + 40

    # Textquelle
    lines = card_data.get("text", [])
    if not lines:
        return base_img, (container_top, 0)

    # Layoutparameter
    container_margin = FRAME_WIDTH + 40
    left_padding = 35
    right_padding = 35
    top_padding = 30
    bottom_padding = 30

    font_size = int(PX_HEIGHT * 0.032)
    font = ImageFont.truetype(str(FONT_PATH), font_size)

    max_text_width = PX_WIDTH - (container_margin * 2) - left_padding - right_padding

    wrapped_lines = layout_textblock(lines, font, max_text_width)

    line_height = int(font_size * 1.18)
    text_height = len(wrapped_lines) * line_height

    container_left = container_margin
    container_right = PX_WIDTH - container_margin
    container_bottom = container_top + top_padding + text_height + bottom_padding

    container_radius = int(PX_HEIGHT * 0.025)

    # Hintergrund schwarz
    draw.rounded_rectangle(
        [container_left, container_top, container_right, container_bottom],
        radius=container_radius,
        fill=(0, 0, 0)
    )

    # Rahmen
    draw.rounded_rectangle(
        [container_left, container_top, container_right, container_bottom],
        radius=container_radius,
        outline=frame_color,
        width=4
    )

    # Text rendern
    y = container_top + top_padding
    for line in wrapped_lines:
        x = container_left + left_padding
        draw.text((x, y), line, fill=(255, 255, 255), font=font)
        y += line_height

    # WICHTIG: Container bounds zurückgeben!
    return base_img, (container_top, container_bottom - container_top)




def build_tool_info_lines(card_data):
    lines = []

    # Class
    if card_data.get("tool_class"):
        cls = card_data["tool_class"]
        lines.append(f"Class: {cls}")

    # Stage requirement
    if card_data.get("requires_target_stage") is not None:
        stage_req = card_data["requires_target_stage"]
        lines.append(f"Stage ≥ {stage_req}")

    # Synergy list
    synergy_list = card_data.get("synergy_with", [])
    if synergy_list:
        joined = ", ".join(synergy_list)
        lines.append(f"Synergy: {joined}")

    # Falls alles leer ist → kein Block
    return lines



def render_secondary_textblock(base_img, info_lines, frame_color, first_block_bounds):
    draw = ImageDraw.Draw(base_img)

    # Position unterhalb des ersten Containers
    first_top, first_height = first_block_bounds
    first_bottom = first_top + first_height
    container_top = first_bottom + 35

    container_margin = FRAME_WIDTH + 40
    left_padding = 35
    right_padding = 35
    top_padding = 20
    bottom_padding = 20

    font_size = int(PX_HEIGHT * 0.028)
    font = ImageFont.truetype(str(FONT_PATH), font_size)

    max_text_width = PX_WIDTH - (container_margin * 2) - left_padding - right_padding

    wrapped_lines = layout_textblock(info_lines, font, max_text_width)

    line_height = int(font_size * 1.18)
    text_height = len(wrapped_lines) * line_height

    container_left = container_margin
    container_right = PX_WIDTH - container_margin
    container_bottom = container_top + top_padding + text_height + bottom_padding

    container_radius = int(PX_HEIGHT * 0.025)

    # Hintergrund schwarz
    draw.rounded_rectangle(
        [container_left, container_top, container_right, container_bottom],
        radius=container_radius,
        fill=(0, 0, 0)
    )

    # Rahmen
    draw.rounded_rectangle(
        [container_left, container_top, container_right, container_bottom],
        radius=container_radius,
        outline=frame_color,
        width=4
    )

    # Text
    y = container_top + top_padding
    for line in wrapped_lines:
        x = container_left + left_padding
        draw.text((x, y), line, fill=(255, 255, 255), font=font)
        y += line_height

    return base_img, (container_top, container_bottom - container_top)



def build_event_dice_lines(card_data):
    dice = card_data.get("dice_effect")
    if not dice:
        return []

    lines = []

    # Würfel 1
    if dice.get("on_1"):
        lines.append(f"1: {dice['on_1']}")

    # Normalbereich = 2–5
    if dice.get("on_normal"):
        normal = dice["on_normal"]
        if normal.lower() not in ["", "normal"]:
            lines.append(f"2–5: {normal}")
        else:
            lines.append(f"2–5: Nichts")

    # Würfel 6
    if dice.get("on_6"):
        lines.append(f"6: {dice['on_6']}")

    return lines



def render_event_dice_block(base_img, dice_lines, frame_color, first_block_bounds):
    draw = ImageDraw.Draw(base_img)

    # Startpunkt
    first_top, first_height = first_block_bounds
    first_bottom = first_top + first_height
    container_top = first_bottom + 35

    container_margin = FRAME_WIDTH + 40
    left_padding = 85
    right_padding = 35
    top_padding = 25
    bottom_padding = 25

    text_font_size = int(PX_HEIGHT * 0.028)
    text_font = ImageFont.truetype(str(FONT_PATH), text_font_size)

    max_text_width = PX_WIDTH - (container_margin * 2) - left_padding - right_padding
    wrapped_lines = layout_textblock(dice_lines, text_font, max_text_width)

    line_height = int(text_font_size * 1.18)
    text_height = len(wrapped_lines) * line_height

    container_left = container_margin
    container_right = PX_WIDTH - container_margin
    container_bottom = container_top + top_padding + text_height + bottom_padding

    container_radius = int(PX_HEIGHT * 0.025)

    # Hintergrund
    draw.rounded_rectangle(
        [container_left, container_top, container_right, container_bottom],
        radius=container_radius,
        fill=(0, 0, 0)
    )

    # Rahmen
    draw.rounded_rectangle(
        [container_left, container_top, container_right, container_bottom],
        radius=container_radius,
        outline=frame_color,
        width=4
    )

    # Würfel laden & skalieren
    dice_icon = Image.open(DICE_ICON_PATH).convert("RGBA")
    icon_size = int(PX_HEIGHT * 0.07)
    dice_icon = dice_icon.resize((icon_size, icon_size), Image.LANCZOS)

    # Containerhöhe zur Zentrierung
    container_height = container_bottom - container_top

    # WÜRFELPOSITION — HORIZONTAL + VERTIKAL
    dice_x = container_left + 25
    dice_y = container_top + (container_height - icon_size) // 2

    # Würfel einfügen
    base_img.paste(dice_icon, (dice_x, dice_y), dice_icon)

    # TEXT STARTET RECHTS NEBEN DEM ICON
    text_x_start = dice_x + icon_size + 25
    y = container_top + top_padding

    # Text zeichnen
    for line in wrapped_lines:
        draw.text((text_x_start, y), line, fill=(255, 255, 255), font=text_font)
        y += line_height

    return base_img, (container_top, container_bottom - container_top)



def render_footer(base_img, footer_text):
    if not footer_text:
        return base_img

    draw = ImageDraw.Draw(base_img)

    # gleiche Fontgröße wie Category
    font_size = int(PX_HEIGHT * 0.035)
    font = ImageFont.truetype(str(FONT_PATH), font_size)

    tw, th = measure_text(footer_text, font)

    # Fixierte Position: am unteren Kartenrand
    bottom_margin = FRAME_WIDTH + 35
    x = (PX_WIDTH - tw) / 2
    y = PX_HEIGHT - bottom_margin - th

    draw.text(
        (x, y),
        footer_text,
        fill=(255, 255, 255, 255),
        font=font
    )

    return base_img



def generate_backside(category_norm, output_path):
    backside_file = BACKSIDE_FILES.get(category_norm)
    if not backside_file:
        raise ValueError(f"Keine Backside-Grafik definiert für Kategorie: {category_norm}")

    backside_path = GFX_PATH / "backsides" / backside_file
    if not backside_path.exists():
        raise FileNotFoundError(f"Backside-Datei fehlt: {backside_path}")

    # Leere Karte
    frame_color = FRAME_COLORS.get(category_norm, "#FFFFFF")

    # Hintergrund laden
    bg = Image.open(backside_path).convert("RGBA")
    bg = bg.resize((PX_WIDTH, PX_HEIGHT), Image.LANCZOS)

    # Rahmen zeichnen
    frame_layer = Image.new("RGBA", (PX_WIDTH, PX_HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(frame_layer)
    draw_frame(draw, PX_WIDTH, PX_HEIGHT, CORNER_RADIUS, FRAME_WIDTH, frame_color)

    # Maskierung
    mask = create_rounded_mask(PX_WIDTH, PX_HEIGHT, CORNER_RADIUS, FRAME_WIDTH)
    img = Image.composite(bg, Image.new("RGBA", (PX_WIDTH, PX_HEIGHT), (0,0,0,0)), mask)
    img = Image.alpha_composite(img, frame_layer)

    # speichern
    img.save(output_path, format="PNG")



def generate_all_backsides():
    out_dir = Path("printservice/out_cards_backside")
    out_dir.mkdir(exist_ok=True)

    for category_norm in BACKSIDE_FILES.keys():
        outfile = out_dir / f"backside_{category_norm.lower().replace(' ', '_')}.png"
        print(f"Erzeuge Rückseite für {category_norm} → {outfile}")
        generate_backside(category_norm, outfile)




# --------------------------------------------------------
# Kartenmaster erzeugen
# --------------------------------------------------------

def generate_card_master(card_data: dict, base_out):
    base_out = Path(base_out)   # <----- WICHTIG

    category_raw = card_data.get("category", "")
    category_norm = normalize_category(category_raw)
    frame_color = FRAME_COLORS.get(category_norm, "#FFFFFF")

    # Kategorie-Unterordner
    output_dir = base_out.parent / category_norm
    output_dir.mkdir(parents=True, exist_ok=True)

    # finaler Ausgabepfad
    output_path = output_dir / base_out.name

    # Hintergrund laden
    bg = Image.open(BACKGROUND_IMAGE).convert("RGBA")
    bg = bg.resize((PX_WIDTH, PX_HEIGHT), Image.LANCZOS)

    # Rahmen zeichnen
    frame_layer = Image.new("RGBA", (PX_WIDTH, PX_HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(frame_layer)
    draw_frame(draw, PX_WIDTH, PX_HEIGHT, CORNER_RADIUS, FRAME_WIDTH, frame_color)

    # Maskierung
    mask = create_rounded_mask(PX_WIDTH, PX_HEIGHT, CORNER_RADIUS, FRAME_WIDTH)
    final_img = Image.composite(bg, Image.new("RGBA", (PX_WIDTH, PX_HEIGHT), (0,0,0,0)), mask)
    final_img = Image.alpha_composite(final_img, frame_layer)

    # NEU: CATEGORY ICON
    final_img = render_category_icon(final_img, category_norm)

    # NEU: Kostenkreis rendern (falls vorhanden)
    final_img = render_cost_circle(final_img, card_data.get("cost"))

    # NEU: Titelblock
    final_img = render_category_header(final_img, category_raw)
    final_img, title_bounds = render_title(final_img, card_data.get("title"))

    # NEU: Contentblock
    final_img, first_block_bounds = render_stage_textblock(final_img, card_data, frame_color, title_bounds)

    # EVENT Würfelwerte
    if category_norm == "EVENT":
        dice_lines = build_event_dice_lines(card_data)

        if dice_lines:
            final_img, second_block_bounds = render_event_dice_block(
                final_img,
                dice_lines,
                frame_color,
                first_block_bounds
            )
            blocks_bottom = second_block_bounds[0] + second_block_bounds[1]
        else:
            blocks_bottom = first_block_bounds[0] + first_block_bounds[1]

    # NEU: Zweiter Container (für APT TOOLS etc.)
    info_lines = build_tool_info_lines(card_data)
    if info_lines:
        final_img, second_block_bounds = render_secondary_textblock(final_img, info_lines, frame_color, first_block_bounds)
        blocks_bottom = second_block_bounds[0] + second_block_bounds[1]
    else:
        blocks_bottom = first_block_bounds[0] + first_block_bounds[1]

    # NEU: Footerblock
    final_img = render_footer(final_img, card_data.get("footer"))

    # TIFF Export
    #cmyk = final_img.convert("CMYK")
    #cmyk.save(output_path, dpi=(DPI, DPI), compression="tiff_lzw")

    # PNG Export
    final_img.save(output_path, format="PNG")

    print(f"✔ Karte erzeugt: {output_path}")


# --------------------------------------------------------
# Main
# --------------------------------------------------------

if __name__ == "__main__":
    json_path = "cards.json"
    cards = load_json(json_path)

    out_dir = Path("printservice/out_cards")
    out_dir.mkdir(exist_ok=True)
    generate_all_backsides()

    for card in cards:
        filename = f"{card['id']}.png"
        output_file = out_dir / filename
        generate_card_master(card, str(output_file))
