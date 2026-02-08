#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageColor
from multiprocessing import Pool

# --------------------------------------------------------
# DPI-Skalierung
# --------------------------------------------------------

BASE_DPI = 300
DPI = 1200
SCALE = DPI / BASE_DPI

WIDTH_MM = 59
HEIGHT_MM = 91

CONTENT_W_MM = 51
CONTENT_H_MM = 83

CONTENT_W = int(CONTENT_W_MM / 25.4 * DPI)
CONTENT_H = int(CONTENT_H_MM / 25.4 * DPI)

PX_WIDTH = int(WIDTH_MM / 25.4 * DPI)
PX_HEIGHT = int(HEIGHT_MM / 25.4 * DPI)

OFFSET_X = (PX_WIDTH - CONTENT_W) // 2
OFFSET_Y = (PX_HEIGHT - CONTENT_H) // 2

# Basis-Pfade
GFX_PATH = Path("gfx/")
BACKGROUND_IMAGE = GFX_PATH / "card_background.png"
FONT_PATH = GFX_PATH / "fonts" / "Coolvetica Rg.otf"
ICON_PATH = GFX_PATH / "icons/"

# Rahmen-Einstellungen (skaliert)
FRAME_WIDTH = int(12 * SCALE)
CORNER_RADIUS = int(40 * SCALE)

# CATEGORY → Rahmenfarbe
FRAME_COLORS = {
    "EVENT":      "#34b9c5",
    "SOC":        "#6bcf63",
    "APT":        "#ff0000",
    "APT TARGETS": "#f45b5b",
    "APTTOOLS":   "#ff0000",
    "TOOL":       "#1a1aff",
    "MANAGEMENT": "#9ef014",
    "INSIDER":    "#f2c94c",
    "DEFENSE":    "#1a1aff",
    "PLACEHOLDER":"#000000"
}

# CATEGORY → ICON-Dateiname
CATEGORY_ICONS = {
    "EVENT":       "event.png",
    "SOC":         "soc.png",
    "APT":         "apt.png",
    "APT TARGETS": "apttarget.png",
    "APTTOOLS":    "apttool.png",
    "TOOL":        "tool.png",
    "MANAGEMENT":  "management.png",
    "INSIDER":     "insider.png",
    "DEFENSE":     "defense.png",
    "PLACEHOLDER": "placeholder.png"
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
    "DEFENSE":     "defense.png",
    "PLACEHOLDER": "soc.png"
}

DICE_FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
DICE_ICON_PATH = GFX_PATH / "icons" / "dice.png"

# -----------------------------------------
# PERFORMANCE: GLOBAL CACHES
# -----------------------------------------

FONT_MAIN = ImageFont.truetype(str(FONT_PATH), 120)
FONT_DICE = ImageFont.truetype(DICE_FONT_PATH, 120)

# Original-Hintergrund vollständig geladen
BACKGROUND_FULL = Image.open(BACKGROUND_IMAGE).convert("RGBA")
BACKGROUND_FULL = BACKGROUND_FULL.resize((PX_WIDTH, PX_HEIGHT), Image.LANCZOS)

# Icons cache
ICON_CACHE = {}

for cat, fn in CATEGORY_ICONS.items():
    p = ICON_PATH / fn
    if p.exists():
        ICON_CACHE[cat] = Image.open(p).convert("RGBA")

DICE_ICON = Image.open(DICE_ICON_PATH).convert("RGBA")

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
    lookup = {
        "APT TOOLS": "APTTOOLS",
        "APT TARGETS": "APT TARGETS",
        "EVENT": "EVENT",
        "SOC": "SOC",
        "TOOL": "TOOL",
        "MANAGEMENT": "MANAGEMENT",
        "INSIDER": "INSIDER",
        "DEFENSE": "DEFENSE",
        "PLACEHOLDER": "PLACEHOLDER"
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

def draw_content_frame(img, color):
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(
        [
            OFFSET_X,
            OFFSET_Y,
            OFFSET_X + CONTENT_W,
            OFFSET_Y + CONTENT_H
        ],
        radius=CORNER_RADIUS,
        outline=color,
        width=FRAME_WIDTH
    )



# --------------------------------------------------------
# Icon-Renderer
# --------------------------------------------------------

def render_category_icon(base_img, category):
    icon = ICON_CACHE.get(category.upper())
    if icon is None:
        return base_img

    target_w = int(PX_WIDTH * 0.12)

    # ICON schon vorgeladen → nur noch skalieren (billiger Filter)
    ratio = target_w / icon.width
    icon_resized = icon.resize((target_w, int(icon.height * ratio)), Image.BILINEAR)

    margin = int((FRAME_WIDTH - 20) * SCALE / 2)
    pos = (
        OFFSET_X + CONTENT_W - icon_resized.width - margin,
        OFFSET_Y + margin
    )

    base_img.alpha_composite(icon_resized, pos)
    return base_img



# --------------------------------------------------------
# Kostenkreis
# --------------------------------------------------------

def render_cost_circle(base_img, cost_value):
    if cost_value is None:
        return base_img

    draw = ImageDraw.Draw(base_img)

    diameter = int(PX_WIDTH * 0.12)
    radius = diameter // 2

    margin = int((FRAME_WIDTH - 25) * SCALE / 2)
    center_x = margin + radius + OFFSET_X
    center_y = margin + radius + OFFSET_Y

    outline_color = (255, 255, 255, 230)
    text_color = (255, 255, 255, 255)

    # Kreis
    draw.ellipse(
        [
            center_x - radius,
            center_y - radius,
            center_x + radius,
            center_y + radius
        ],
        fill=None,
        outline=outline_color,
        width=int(4 * SCALE)
    )

    text = f"-{cost_value}" if cost_value > 0 else str(cost_value)

    font_size = int(diameter * 0.60)
    font = ImageFont.truetype(str(FONT_PATH), font_size)

    bbox = font.getbbox(text)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]

    optical_offset = font_size * -0.2

    text_x = center_x - tw / 2 - bbox[0] / 2
    text_y = center_y - th / 2 - bbox[1] / 2 + optical_offset

    draw.text((text_x, text_y), text, fill=text_color, font=font)
    return base_img


# --------------------------------------------------------
# Textmessung + Umbruch
# --------------------------------------------------------

def measure_text(text, font):
    try:
        bbox = font.getbbox(text)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        return tw, th
    except:
        mask = font.getmask(text)
        return mask.size


def wrap_text(text, font, max_width):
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


# --------------------------------------------------------
# CATEGORY-Header
# --------------------------------------------------------

def render_category_header(base_img, category):
    draw = ImageDraw.Draw(base_img)

    font_size = int(PX_HEIGHT * 0.035)
    font = ImageFont.truetype(str(FONT_PATH), font_size)

    text = category.upper()
    bbox = font.getbbox(text)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]

    top_margin = int((FRAME_WIDTH + 15) * SCALE / 2)

    text_x = (PX_WIDTH - tw) / 2
    text_y = OFFSET_Y + top_margin

    draw.text((text_x, text_y), text, fill=(255, 255, 255, 200), font=font)
    return base_img


# --------------------------------------------------------
# Titelblock
# --------------------------------------------------------

def render_title(base_img, title_text):
    draw = ImageDraw.Draw(base_img)

    font_size = int(PX_HEIGHT * 0.065)
    font = ImageFont.truetype(str(FONT_PATH), font_size)

    left_margin  = int((FRAME_WIDTH + 40) * SCALE / 2)
    right_margin = int((FRAME_WIDTH + 40) * SCALE / 2)

    max_width = PX_WIDTH - left_margin - right_margin

    lines = wrap_text(title_text, font, max_width)

    start_y = int((FRAME_WIDTH + 115) * SCALE / 2)
    y = start_y + OFFSET_Y
    line_spacing = int(font_size * 0.95)

    for line in lines:
        tw, _ = measure_text(line, font)
        x = (PX_WIDTH - tw) / 2
        draw.text((x, y), line, fill=(255, 255, 255), font=font)
        y += line_spacing

    total_height = y - start_y
    return base_img, (start_y, total_height)


# --------------------------------------------------------
# Generischer Textblock-Renderer
# --------------------------------------------------------

def layout_textblock(lines, font, max_width):
    final = []
    for line in lines:
        wrapped = wrap_text(line, font, max_width)
        final.extend(wrapped)
    return final


def render_stage_textblock(base_img, card_data, frame_color, title_bounds, category):
    draw = ImageDraw.Draw(base_img)

    title_start, title_height = title_bounds
    title_bottom = title_start + title_height

    container_top = title_bottom + int(40 * SCALE)

    lines = card_data.get("text", [])
    if not lines:
        return base_img, (container_top, 0)

    container_margin = int((FRAME_WIDTH + 40) * SCALE / 2)
    left_padding = int(25 * SCALE)
    right_padding = int(25 * SCALE)
    top_padding = int(20 * SCALE)
    bottom_padding = int(20 * SCALE)

    font_size = int(PX_HEIGHT * 0.032)
    font = ImageFont.truetype(str(FONT_PATH), font_size)

    max_text_width = PX_WIDTH - (container_margin * 2) - left_padding - right_padding - OFFSET_X

    wrapped = layout_textblock(lines, font, max_text_width)

    line_height = int(font_size * 1.18)
    text_height = len(wrapped) * line_height - (OFFSET_Y / 2)

    container_left = container_margin + (OFFSET_X / 2)
    container_right = PX_WIDTH - container_margin - (OFFSET_X / 2)
    container_bottom = (
        container_top + top_padding + text_height + bottom_padding + OFFSET_Y
    )

    container_radius = int(PX_HEIGHT * 0.025)

    # Hintergrundbox
    if category != "PLACEHOLDER":
        draw.rounded_rectangle(
            [container_left, container_top, container_right, container_bottom],
            radius=container_radius,
            fill=(0, 0, 0)
        )
    else:
        draw.rounded_rectangle(
            [container_left, container_top, container_right, container_bottom],
            radius=container_radius,
            fill=(255, 255, 255)
        )

    draw.rounded_rectangle(
        [container_left, container_top, container_right, container_bottom],
        radius=container_radius,
        outline=frame_color,
        width=int(4 * SCALE)
    )

    y = container_top + top_padding
    for line in wrapped:
        x = container_left + left_padding
        draw.text((x, y), line, fill=(255, 255, 255), font=font)
        y += line_height

    return base_img, (container_top, container_bottom - container_top)


# --------------------------------------------------------
# Tool-Info
# --------------------------------------------------------

def build_tool_info_lines(card_data):
    lines = []

    if card_data.get("tool_class"):
        lines.append(f"Class: {card_data['tool_class']}")

    if card_data.get("requires_target_stage") is not None:
        lines.append(f"Stage ≥ {card_data['requires_target_stage']}")

    synergy = card_data.get("synergy_with", [])
    if synergy:
        joined = ", ".join(synergy)
        lines.append(f"Synergy: {joined}")

    return lines


def render_secondary_textblock(base_img, info_lines, frame_color, first_bounds):
    draw = ImageDraw.Draw(base_img)

    first_top, first_height = first_bounds
    first_bottom = first_top + first_height
    container_top = first_bottom + int(35 * SCALE)

    container_margin = int((FRAME_WIDTH + 40) * SCALE / 2)
    left_padding = int(35 * SCALE)
    right_padding = int(35 * SCALE)
    top_padding = int(20 * SCALE)
    bottom_padding = int(20 * SCALE)

    font_size = int(PX_HEIGHT * 0.028)
    font = ImageFont.truetype(str(FONT_PATH), font_size)

    max_text_width = PX_WIDTH - (container_margin * 2) - left_padding - right_padding - OFFSET_X

    wrapped = layout_textblock(info_lines, font, max_text_width)

    line_height = int(font_size * 1.18)
    text_height = len(wrapped) * line_height - (OFFSET_Y / 2)

    container_left = container_margin + (OFFSET_X / 2)
    container_right = PX_WIDTH - container_margin - (OFFSET_X / 2)
    container_bottom = (
        container_top + top_padding + text_height + bottom_padding + OFFSET_Y
    )

    radius = int(PX_HEIGHT * 0.025)

    draw.rounded_rectangle(
        [container_left, container_top, container_right, container_bottom],
        radius=radius,
        fill=(0, 0, 0)
    )

    draw.rounded_rectangle(
        [container_left, container_top, container_right, container_bottom],
        radius=radius,
        outline=frame_color,
        width=int(4 * SCALE)
    )

    y = container_top + top_padding
    for line in wrapped:
        x = container_left + left_padding
        draw.text((x, y), line, fill=(255, 255, 255), font=font)
        y += line_height

    return base_img, (container_top, container_bottom - container_top)


# --------------------------------------------------------
# EVENT-Würfelblock
# --------------------------------------------------------

def build_event_dice_lines(card_data):
    dice = card_data.get("dice_effect")
    if not dice:
        return []

    lines = []

    if dice.get("on_1"):
        lines.append(f"1: {dice['on_1']}")

    normal = dice.get("on_normal")
    if normal:
        if normal.lower() not in ["", "normal"]:
            lines.append(f"2–5: {normal}")
        else:
            lines.append("2–5: Nichts")

    if dice.get("on_6"):
        lines.append(f"6: {dice['on_6']}")

    return lines


def render_event_dice_block(base_img, dice_lines, frame_color, first_bounds):
    draw = ImageDraw.Draw(base_img)

    first_top, first_height = first_bounds
    first_bottom = first_top + first_height

    # Dice block startet IM CONTENT-BEREICH
    container_top = first_bottom + int(35 * SCALE)

    # Ränder im Content
    container_margin = int(40 * SCALE)
    left_padding = int(85 * SCALE)
    right_padding = int(35 * SCALE)
    top_padding = int(25 * SCALE)
    bottom_padding = int(25 * SCALE)

    # Content-Begrenzung
    content_left = OFFSET_X
    content_right = OFFSET_X + CONTENT_W

    # Schrift
    text_font_size = int(PX_HEIGHT * 0.028)
    text_font = ImageFont.truetype(str(FONT_PATH), text_font_size)

    max_text_width = CONTENT_W - left_padding - right_padding
    wrapped = layout_textblock(dice_lines, text_font, max_text_width)

    line_height = int(text_font_size * 1.18)
    text_height = len(wrapped) * line_height

    # Container-Koordinaten
    container_left = content_left + container_margin
    container_right = content_right - container_margin
    container_bottom = container_top + top_padding + text_height + bottom_padding

    radius = int(PX_HEIGHT * 0.025)

    # Hintergrund
    draw.rounded_rectangle(
        [container_left, container_top, container_right, container_bottom],
        radius=radius,
        fill=(0, 0, 0)
    )

    # Rahmen
    draw.rounded_rectangle(
        [container_left, container_top, container_right, container_bottom],
        radius=radius,
        outline=frame_color,
        width=int(4 * SCALE)
    )

    # Dice-Icon
    dice_icon = Image.open(DICE_ICON_PATH).convert("RGBA")
    icon_size = int(PX_HEIGHT * 0.07)
    dice_icon = dice_icon.resize((icon_size, icon_size), Image.LANCZOS)

    container_height = container_bottom - container_top

    dice_x = container_left + int(25 * SCALE)
    dice_y = container_top + (container_height - icon_size) // 2

    # IMPORTANT: Koordinaten müssen int sein
    base_img.paste(dice_icon, (int(dice_x), int(dice_y)), dice_icon)

    # Text
    text_x_start = dice_x + icon_size + int(25 * SCALE)
    y = container_top + top_padding

    for line in wrapped:
        draw.text((int(text_x_start), int(y)), line, fill=(255, 255, 255), font=text_font)
        y += line_height

    return base_img, (container_top, container_bottom - container_top)



# --------------------------------------------------------
# Footer
# --------------------------------------------------------

def render_footer(base_img, footer_text):
    if not footer_text:
        return base_img

    draw = ImageDraw.Draw(base_img)

    font_size = int(PX_HEIGHT * 0.035)
    font = ImageFont.truetype(str(FONT_PATH), font_size)

    tw, th = measure_text(footer_text, font)

    bottom_margin = int((FRAME_WIDTH + 35) * SCALE / 2)
    x = (PX_WIDTH - tw) / 2
    y = PX_HEIGHT - bottom_margin - th - OFFSET_Y

    draw.text((x, y), footer_text, fill=(255, 255, 255), font=font)
    return base_img


# --------------------------------------------------------
# Karten-Rückseite
# --------------------------------------------------------

def generate_backside(category_norm, output_path):
    backside_file = BACKSIDE_FILES.get(category_norm)
    if not backside_file:
        raise ValueError(f"Keine Backside-Grafik definiert für Kategorie: {category_norm}")

    backside_path = GFX_PATH / "backsides" / backside_file
    if not backside_path.exists():
        raise FileNotFoundError(f"Backside-Datei fehlt: {backside_path}")

    frame_color = FRAME_COLORS.get(category_norm, "#FFFFFF")

    # Bild laden & auf volle Kartengröße skalieren
    bg = Image.open(backside_path).convert("RGBA")
    bg = bg.resize((PX_WIDTH, PX_HEIGHT), Image.LANCZOS)


    # Basis-Hintergrund in Rahmenfarbe
    r, g, b = ImageColor.getrgb(frame_color)
    base = Image.new("RGBA", (PX_WIDTH, PX_HEIGHT), (r, g, b, 255)) 
    # base ist ein vollfarbiges Bild in Rahmenfarbe (RGB + Alpha 255)


    # Maske erzeugen (definiert den abgerundeten INHALTSbereich)
    mask = create_rounded_mask(PX_WIDTH, PX_HEIGHT, CORNER_RADIUS, FRAME_WIDTH)

    # 1) Das finale Bild zusammensetzen:
    # Image.composite(Vordergrund=bg, Hintergrund=base, mask)
    #
    # Wo mask hell (innen): Zeige 'bg' (Leiterbahnen).
    # Wo mask dunkel (außen/Ecken): Zeige 'base' (Rahmenfarbe).
    #
    img = Image.composite(bg, base, mask) 

    img.save(output_path, format="PNG")


def generate_all_backsides():
    out_dir = Path("printservice/out_cards_backside")
    out_dir.mkdir(exist_ok=True)

    for category_norm in BACKSIDE_FILES.keys():
        outfile = out_dir / f"backside_{category_norm.lower().replace(' ', '_')}.png"
        print(f"Erzeuge Rückseite für {category_norm} → {outfile}")
        generate_backside(category_norm, outfile)


# --------------------------------------------------------
# Kartenmaster renderer
# --------------------------------------------------------

def generate_card_master(card_data: dict, base_out):
    base_out = Path(base_out)

    category_raw = card_data.get("category", "")
    category_norm = normalize_category(category_raw)
    frame_color = FRAME_COLORS.get(category_norm, "#FFFFFF")

    # Kategorie-Unterordner
    output_dir = base_out.parent / category_norm
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / base_out.name

    # Hintergrund
    bg = BACKGROUND_FULL
    content_bg = bg.crop((
        OFFSET_X,
        OFFSET_Y,
        OFFSET_X + CONTENT_W,
        OFFSET_Y + CONTENT_H
    ))

    # Rahmenlayer
    frame_layer = Image.new("RGBA", (PX_WIDTH, PX_HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(frame_layer)
    draw_frame(draw, PX_WIDTH, PX_HEIGHT, CORNER_RADIUS, FRAME_WIDTH, frame_color)

    # Abrundungsmaske NUR für den inneren Bereich
    mask = create_rounded_mask(CONTENT_W, CONTENT_H, CORNER_RADIUS - FRAME_WIDTH, 0)


    # Basis-Hintergrund in Rahmenfarbe
    r, g, b = ImageColor.getrgb(frame_color)
    base = Image.new("RGBA", (PX_WIDTH, PX_HEIGHT), (r, g, b, 255)) 
    # base ist ein vollfarbiges Bild in Rahmenfarbe (RGB + Alpha 255)

    # Leiterbahn-Hintergrund
    bg = BACKGROUND_FULL
    bg = bg.resize((PX_WIDTH, PX_HEIGHT), Image.LANCZOS)
    # bg ist das Leiterbahnen-Muster

    # Maske erzeugen (definiert den abgerundeten INHALTSbereich)
    mask = create_rounded_mask(CONTENT_W, CONTENT_H, CORNER_RADIUS - FRAME_WIDTH, 0)

    masked_content = Image.composite(
        content_bg,
        Image.new("RGBA", (CONTENT_W, CONTENT_H), (0,0,0,0)),
        mask
    )

    final_img = base.copy()
    final_img.paste(masked_content, (OFFSET_X, OFFSET_Y), mask)

    # Icon
    final_img = render_category_icon(final_img, category_norm)

    # Kostenkreis
    final_img = render_cost_circle(final_img, card_data.get("cost"))

    # Kategorie-Header
    final_img = render_category_header(final_img, category_raw)

    # Titelblock
    final_img, title_bounds = render_title(final_img, card_data.get("title"))

    # Haupttextblock
    final_img, first_block_bounds = render_stage_textblock(
        final_img, card_data, frame_color, title_bounds, category_raw
    )

    # Event-Würfelblock
    if category_norm == "EVENT":
        dice_lines = build_event_dice_lines(card_data)
        if dice_lines:
            final_img, second_bounds = render_event_dice_block(
                final_img, dice_lines, frame_color, first_block_bounds
            )
            blocks_bottom = second_bounds[0] + second_bounds[1]
        else:
            blocks_bottom = first_block_bounds[0] + first_block_bounds[1]
    else:
        blocks_bottom = first_block_bounds[0] + first_block_bounds[1]

    # Sekundärer Info-Block (z. B. Tools)
    info_lines = build_tool_info_lines(card_data)
    if info_lines:
        final_img, second_bounds = render_secondary_textblock(
            final_img, info_lines, frame_color, first_block_bounds
        )
        blocks_bottom = second_bounds[0] + second_bounds[1]

    # Footer
    final_img = render_footer(final_img, card_data.get("footer"))

    # PNG Export
    final_img.save(output_path, format="PNG", dpi=(DPI, DPI))

    print(f"✔ Karte erzeugt: {output_path}")



# --------------------------------------------------------
# MAIN
# --------------------------------------------------------

if __name__ == "__main__":
    json_path = "cards_enhanced_balanced_v4_fixed.json"
    #json_path = "placeholder_cards.json"
    cards = load_json(json_path)

    out_dir = Path("printservice/out_cards")
    out_dir.mkdir(exist_ok=True)

    generate_all_backsides()

    def worker(args):
        card, out = args
        generate_card_master(card, out)

    tasklist = [
        (card, out_dir / f"{card['id']}.png")
        for card in cards
    ]

    with Pool() as p:
        p.map(worker, tasklist)
