#!/usr/bin/env python3
"""
SOC-Panic Card Generator

- Liest Karten aus cards.json
- Rendert Einzelkarten (Vorderseiten) als PNG
- Erzeugt zusätzlich US-Letter-Druckbögen mit 3x3 Karten
- Erzeugt 3x3-Rückseitenseiten pro Back-Typ

Voraussetzungen:
    pip install pillow

Aufruf:
    python3 generate_soc_panic_cards.py cards.json
"""

import json
import math
import os
import re
import sys
from typing import Any, Dict, List

from PIL import Image, ImageDraw, ImageFont

from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, LETTER

from PyPDF2 import PdfMerger
import glob

# ---------------------------------------------------------------------------
# Globale Einstellungen
# ---------------------------------------------------------------------------

DPI = 600  # Druckauflösung

# Kartengröße (Breite x Höhe in mm)
CARD_WIDTH_MM  = 59
#55 SIGEL
CARD_HEIGHT_MM = 91

# A4 Format (Hochformat)
#PAGE_WIDTH_MM = 210
#PAGE_HEIGHT_MM = 297

# LETTER Format
PAGE_WIDTH_MM = 216
PAGE_HEIGHT_MM = 280

# Ränder für A4 Format LP799 Vorlage
MARGIN_LEFT_MM = 15
MARGIN_RIGHT_MM = 15
MARGIN_TOP_MM = 10
MARGIN_BOTTOM_MM = 10

# Abstand horizontal + vertikal
CARD_GAP_MM_HORIZONTAL = 10


# Ränder für A4 Format LP799 Vorlage
MARGIN_LEFT_MM = 13
MARGIN_RIGHT_MM = 13
MARGIN_TOP_MM = 7
MARGIN_BOTTOM_MM = 7

# Abstand horizontal + vertikal
CARD_GAP_MM_HORIZONTAL = 5



# Innenränder nur für die Kartengrafik selbst (nicht die Seitenränder!)
PANEL_MARGIN_LEFT_MM = 4.0
PANEL_MARGIN_RIGHT_MM = 4.0
PANEL_MARGIN_TOP_MM = 5.0
PANEL_MARGIN_BOTTOM_MM = 5.0

# Duplex-Korrektur (in mm)
DUPLEX_OFFSET_X_MM = 0     # positiv = nach rechts
DUPLEX_OFFSET_Y_MM = 0     # positiv = nach unten

AUTO_FLIP_BACKSIDE = False
AUTO_MIRROR_BACKSIDE = False

LIGHT_PREVIEW_MODE = False   # True = nur Raster erzeugen
GENERATE_DUPLEX_TEST = False

# Pfade
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CARDS_JSON_DEFAULT = os.path.join(BASE_DIR, "cards.json")
BACKGROUND_PATH = os.path.join(BASE_DIR, "images", "background01.png")
FONT_PATH = os.path.join(BASE_DIR, "fonts", "Coolvetica Rg.otf")
OUT_DIR = os.path.join(BASE_DIR, "out_cards")

# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def mm_to_px(mm: float) -> int:
    """Millimeter in Pixel (bei globalem DPI) umrechnen."""
    return int(round(mm / 25.4 * DPI))

def rotate_for_sigel(card_img: Image.Image) -> Image.Image:
    """
    Dreht eine fertige Hochformat-Karte um 90° im Uhrzeigersinn
    für das SIGEL 85×55 Querformat.
    """
    return card_img.rotate(-90, expand=True)

def save_png_as_pdf(png_path, pdf_path):
    """
    Konvertiert ein A4-PNG in ein druckstabiles PDF (300 DPI).
    """
    c = canvas.Canvas(pdf_path, pagesize=A4)

    # Bild auf komplette Seite legen
    c.drawImage(png_path, 0, 0, width=A4[0], height=A4[1])
    c.showPage()
    c.save()

def save_png_as_pdf_letter(png_path, pdf_path):
    """
    Konvertiert ein LETTER-PNG in ein druckstabiles PDF (300 DPI).
    """
    c = canvas.Canvas(pdf_path, pagesize=LETTER)

    # Bild auf komplette Seite legen
    c.drawImage(png_path, 0, 0, width=LETTER[0], height=LETTER[1])
    c.showPage()
    c.save()

# Karten- und Seitengröße in Pixeln
CARD_W = mm_to_px(CARD_WIDTH_MM)
CARD_H = mm_to_px(CARD_HEIGHT_MM)

PAGE_W = mm_to_px(PAGE_WIDTH_MM)
PAGE_H = mm_to_px(PAGE_HEIGHT_MM)

MARGIN_LEFT = mm_to_px(MARGIN_LEFT_MM)
MARGIN_RIGHT = mm_to_px(MARGIN_RIGHT_MM)
MARGIN_TOP = mm_to_px(MARGIN_TOP_MM)
MARGIN_BOTTOM = mm_to_px(MARGIN_BOTTOM_MM)
CARD_GAP = mm_to_px(CARD_GAP_MM_HORIZONTAL)


def ensure_output_dir() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)


def slugify(text: str) -> str:
    """Einfache Slug-Funktion für Dateinamen."""
    text = (text or "").lower().strip()
    text = text.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    allowed = "abcdefghijklmnopqrstuvwxyz0123456789_-"
    out = []
    for ch in text.replace(" ", "_"):
        out.append(ch if ch in allowed else "_")
    result = "".join(out)
    return result or "card"


# ---------------------------------------------------------------------------
# Farben / Stil C (Kategorie-Farbcode)
# ---------------------------------------------------------------------------

BASE_BG_COLOR = "#04151C"   # dunkles Blaugrün (Außen)
PANEL_BG_FALLBACK = "#021015"

CATEGORY_COLORS: Dict[str, str] = {
    "APT TARGETS": "#F28C28",   # orange
    "APT TOOLS":   "#34B9C5",   # cyan
    "DEFENSE":     "#6BCF63",   # grün
    "EVENT":       "#F45B5B",   # rot
    "INSIDER":     "#F2C94C",   # gelb
    "BUG":         "#F2C94C",
    "INSIDER/BUG": "#F2C94C",
    "MANAGEMENT":  "#BB6BD9",   # violett
}

DEFAULT_ACCENT = "#F28C28"
TEXT_COLOR = "#F5F7FA"
MUTED_TEXT_COLOR = "#AEB6BF"

# Overlay zum Abdunkeln des Hintergrundes
# Wenn dir der Hintergrund zu dunkel wird: Wert z. B. auf 40–60 reduzieren
OVERLAY_ALPHA = 120  # 0-255

BORDER_COLOR = "#F28C28"

# ---------------------------------------------------------------------------
# Fonts
# ---------------------------------------------------------------------------

def load_font(size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except OSError:
        # Fallback – nicht schön, aber funktional
        return ImageFont.load_default()


def get_fonts() -> Dict[str, ImageFont.FreeTypeFont]:
    """Fontgrößen an Kartenhöhe gekoppelt."""
    title_size = int(CARD_H * 0.1)
    cat_size = int(CARD_H * 0.035)
    body_size = int(CARD_H * 0.048)
    footer_size = int(CARD_H * 0.032)
    circle_size = int(CARD_H * 0.04)
    icon_size = int(CARD_H * 0.05)

    return {
        "title": load_font(title_size),
        "category": load_font(cat_size),
        "body": load_font(body_size),
        "footer": load_font(footer_size),
        "circle": load_font(circle_size),
        "icon": load_font(icon_size),
    }


def text_size(draw: ImageDraw.ImageDraw, text: str,
              font: ImageFont.FreeTypeFont) -> (int, int):
    if not text:
        return 0, 0
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def wrap_text(draw: ImageDraw.ImageDraw, text: str,
              font: ImageFont.FreeTypeFont,
              max_width: int) -> List[str]:
    """Zeilen umbrechen basierend auf Render-Breite."""
    text = text.strip()
    if not text:
        return []

    words = text.split()
    lines: List[str] = []
    current = words[0]
    for w in words[1:]:
        test = current + " " + w
        w_test, _ = text_size(draw, test, font)
        if w_test <= max_width:
            current = test
        else:
            lines.append(current)
            current = w
    lines.append(current)
    return lines


# ---------------------------------------------------------------------------
# Hintergrund
# ---------------------------------------------------------------------------

def load_background_inner(inner_w: int, inner_h: int) -> Image.Image:
    """Hintergrund laden und auf inneren Bereich fitten/croppen."""
    if not os.path.exists(BACKGROUND_PATH):
        return Image.new("RGB", (inner_w, inner_h), PANEL_BG_FALLBACK)

    bg = Image.open(BACKGROUND_PATH).convert("RGB")
    scale = max(inner_w / bg.width, inner_h / bg.height)
    new_size = (int(bg.width * scale), int(bg.height * scale))
    bg = bg.resize(new_size, Image.LANCZOS)

    left = (bg.width - inner_w) // 2
    top = (bg.height - inner_h) // 2
    bg = bg.crop((left, top, left + inner_w, top + inner_h))
    return bg


_BACKGROUND_CACHE: Dict[tuple[int, int], Image.Image] = {}


def get_background(inner_w: int, inner_h: int) -> Image.Image:
    """Gibt gecachten Hintergrund zurück (pro Kartengröße), oder lädt neu."""
    key = (inner_w, inner_h)
    if key not in _BACKGROUND_CACHE:
        _BACKGROUND_CACHE[key] = load_background_inner(inner_w, inner_h)
    return _BACKGROUND_CACHE[key].copy()


# ---------------------------------------------------------------------------
# Karten-Logik
# ---------------------------------------------------------------------------

def normalize_card(raw: Dict[str, Any]) -> Dict[str, Any]:
    """
    Vereinheitlicht die Felder:
    - title
    - category
    - text (Liste von Zeilen)
    - footer
    - id
    """
    card = dict(raw)

    # ID
    if not card.get("id"):
        base = card.get("title") or "card"
        card["id"] = slugify(base)

    # Kategorie
    cat = card.get("category") or card.get("set") or card.get("type") or ""
    card["category"] = str(cat).strip()

    # Text: kann string oder liste sein
    text_field = card.get("text", [])
    lines: List[str]
    if isinstance(text_field, list):
        lines = [str(l) for l in text_field]
    else:
        # String → Zeilen splitten (am besten \n)
        lines = [l.strip() for l in str(text_field).split("\n") if l.strip()]
    card["text"] = lines

    # Footer
    footer = card.get("footer", "")
    card["footer"] = str(footer)

    return card


def extract_points_text(card: Dict[str, Any]) -> str:
    """
    Für den Punkte-Kreis nur die Zahl (z.B. „-2“, „+5“, „10“),
    falls im Footer oder Cost vorhanden. Fallback: verkürzter Footer.
    """
    footer = card.get("footer", "")
    cost = card.get("cost")
    if cost not in (None, ""):
        return str(cost)

    m = re.search(r"([+-]?\d+)", str(footer))
    if m:
        return m.group(1)

    return str(footer)[:8]


# ---------------------------------------------------------------------------
# Panel-Bau (Front & Back können das nutzen)
# ---------------------------------------------------------------------------

def build_card_panel(accent_color: str) -> tuple[Image.Image, Dict[str, int]]:
    """
    Baut das komplette Innenpanel einer Karte:
      - erstellt leere 60x85mm Karte (RGBA)
      - berechnet Innenränder
      - rendert Hintergrund (mit runder Maske)
      - legt optional Overlay darüber
      - zeichnet den abgerundeten Rahmen
      - gibt fertiges Card-Image + Panelkoordinaten zurück
    """

    # Leere Grundkarte (RGBA für Transparenz/Komposition)
    card = Image.new("RGBA", (CARD_W, CARD_H), (255, 255, 255, 255))

    # Innenränder der Karte (mm → px)
    inner_left   = mm_to_px(PANEL_MARGIN_LEFT_MM)
    inner_top    = mm_to_px(PANEL_MARGIN_TOP_MM)
    inner_right  = CARD_W - mm_to_px(PANEL_MARGIN_RIGHT_MM)
    inner_bottom = CARD_H - mm_to_px(PANEL_MARGIN_BOTTOM_MM)

    # Horizontal: 4 mm nach links, +6 mm Breite
    inner_left -= mm_to_px(2)
    inner_right += mm_to_px(2)

    # Vertikal: 3 mm nach oben, +5 mm Höhe
    inner_top -= mm_to_px(3)
    inner_bottom += mm_to_px(3)

    inner_w = inner_right - inner_left
    inner_h = inner_bottom - inner_top

    # Abrundungsradius
    radius = int(min(CARD_W, CARD_H) * 0.08)

    # Hintergrund besorgen
    bg = get_background(inner_w, inner_h)

    # Runde Maske für Panel
    mask = Image.new("L", (inner_w, inner_h), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle(
        (0, 0, inner_w, inner_h),
        radius=radius,
        fill=255
    )

    # Hintergrund ins Panel einsetzen
    card.paste(bg, (inner_left, inner_top), mask)

    # Overlay (leicht abdunkeln für besseren Kontrast)
    #if OVERLAY_ALPHA > 0:
    overlay = Image.new("RGBA", (inner_w, inner_h), (0, 0, 0, OVERLAY_ALPHA))
    #    card.paste(overlay, (inner_left, inner_top), mask)

    # Rahmen zeichnen
    draw = ImageDraw.Draw(card)
    border_width = max(3, int(min(CARD_W, CARD_H) * 0.04))

    draw.rounded_rectangle(
        (inner_left, inner_top, inner_right, inner_bottom),
        radius=radius,
        outline=accent_color,
        width=border_width,
    )

    panel_rect: Dict[str, int] = {
        "left": inner_left,
        "top": inner_top,
        "right": inner_right,
        "bottom": inner_bottom,
        "width": inner_w,
        "height": inner_h,
        "radius": radius,
        "border_width": border_width,
    }

    return card, panel_rect


# ---------------------------------------------------------------------------
# Vorderseite rendern
# ---------------------------------------------------------------------------

def draw_card(card: Dict[str, Any],
              fonts: Dict[str, ImageFont.FreeTypeFont]) -> Image.Image:
    # Kategorie / Akzentfarbe
    cat = (card.get("category") or "").upper()
    accent = CATEGORY_COLORS.get(cat, DEFAULT_ACCENT)

    # Panel (Hintergrund + Rahmen)
    img, panel = build_card_panel(accent)
    draw = ImageDraw.Draw(img)

    # Innenabstand innerhalb des Panels (für Text)
    inner_margin = int(min(CARD_W, CARD_H) * 0.08)

    inner_left = panel["left"]
    inner_top = panel["top"]
    inner_right = panel["right"]
    inner_bottom = panel["bottom"]

    content_left = inner_left + inner_margin
    content_top = inner_top + inner_margin
    content_right = inner_right - inner_margin
    content_bottom = inner_bottom - inner_margin
    content_width = content_right - content_left

    f_title = fonts["title"]
    f_cat = fonts["category"]
    f_body = fonts["body"]
    f_footer = fonts["footer"]
    f_circle = fonts["circle"]
    f_icon = fonts["icon"]

    x = content_left
    y = content_top

    # Kategorie / Kartentyp oben links
    if cat:
        cat_text = cat
        draw.text((x, y), cat_text, font=f_cat, fill=accent)
        _, cat_h = text_size(draw, cat_text, f_cat)
        y += cat_h + int(CARD_H * 0.01)
    else:
        y += int(CARD_H * 0.005)

    # -----------------------------------------
    # Icon oben rechts (Unicode, Emoji oder PNG)
    # -----------------------------------------
    icon = card.get("icon")

    if icon and str(icon).strip():
        icon_str = str(icon)
        # Falls Unicode / Emoji / Textsymbol → direkt zeichnen
        if (len(icon_str) == 1) or (len(icon_str) <= 2 and icon_str.isprintable()):
            iw, ih = text_size(draw, icon_str, f_icon)
            draw.text(
                (content_right - iw, content_top),
                icon_str,
                font=f_icon,
                fill=accent,
            )

        # Falls PNG angegeben ist → laden & skalieren
        elif icon_str.lower().endswith(".png"):
            icon_path = os.path.join(BASE_DIR, "icons", icon_str)
            if os.path.exists(icon_path):
                ico = Image.open(icon_path).convert("RGBA")
                target = int(CARD_H * 0.07)
                ico = ico.resize((target, target), Image.LANCZOS)
                img.paste(ico, (content_right - target, content_top), ico)

    # Titel
    title = card.get("title", "")
    if title:
        title_lines = wrap_text(draw, title, f_title, content_width)
        for line in title_lines:
            draw.text((x, y), line, font=f_title, fill=accent)
            _, line_h = text_size(draw, line, f_title)
            y += line_h + int(CARD_H * 0.004)

    # Abstand zwischen Titel und Body
    y += int(CARD_H * 0.06)

    # Body-Text (Bullet-Liste)
    body_lines_rendered: List[str] = []
    for raw_line in card.get("text", []):
        if not raw_line.strip():
            body_lines_rendered.append("")
            continue
        #bullet = "• " + raw_line.strip()
        bullet = "" + raw_line.strip()
        wrapped = wrap_text(draw, bullet, f_body, content_width)
        body_lines_rendered.extend(wrapped)

    # Platz für Footer + Punktkreis freihalten
    bottom_reserved = int(CARD_H * 0.18)
    max_body_y = content_bottom - bottom_reserved

    for line in body_lines_rendered:
        if not line:
            y += int(CARD_H * 0.008)
            continue
        _, line_h = text_size(draw, line, f_body)
        if y + line_h > max_body_y:
            # kein Platz mehr – dezent kennzeichnen
            ell = "…"
            draw.text((x, max_body_y), ell, font=f_body, fill=MUTED_TEXT_COLOR)
            break
        draw.text((x, y), line, font=f_body, fill=TEXT_COLOR)
        y += line_h + int(CARD_H * 0.003)

    # Footer unten links
    footer = card.get("footer", "")
    if footer:
        footer_lines = wrap_text(draw, footer, f_footer, int(content_width * 0.65))
        # Höhe berechnen
        total_footer_h = 0
        line_heights = []
        for fl in footer_lines:
            _, fh = text_size(draw, fl, f_footer)
            fh2 = fh + int(CARD_H * 0.002)
            line_heights.append(fh2)
            total_footer_h += fh2

        fy = content_bottom - total_footer_h
        for fl, fh2 in zip(footer_lines, line_heights):
            draw.text((content_left, fy), fl, font=f_footer, fill=MUTED_TEXT_COLOR)
            fy += fh2

    # Punkte-Kreis unten rechts
    points_text = extract_points_text(card)
    if points_text:
        circle_radius = int(min(CARD_W, CARD_H) * 0.075)
        cx = content_right - circle_radius
        cy = content_bottom - circle_radius

        # Kreis zeichnen
        draw.ellipse(
            (cx - circle_radius, cy - circle_radius,
             cx + circle_radius, cy + circle_radius),
            outline=accent,
            width=max(3, circle_radius // 6),
        )

        # exakte Bounding-Box für den Text
        bbox = draw.textbbox((0, 0), points_text, font=f_circle)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]

        # bbox-Offset berücksichtigen
        tx = cx - text_w / 2 - bbox[0]
        ty = cy - text_h / 2 - bbox[1]

        draw.text((tx, ty), points_text, font=f_circle, fill=accent)

    return img



# ---------------------------------------------------------------------------
# Karten laden / erzeugen
# ---------------------------------------------------------------------------

def load_cards(json_path: str) -> List[Dict[str, Any]]:
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict) and "cards" in data:
        cards_raw = data["cards"]
    elif isinstance(data, list):
        cards_raw = data
    else:
        raise ValueError("cards.json muss ein Array oder ein Objekt mit 'cards' enthalten.")
    cards = [normalize_card(c) for c in cards_raw]
    return cards

def generate_cards(json_path: str) -> None:
    cards = load_cards(json_path)
    fonts = get_fonts()
    ensure_output_dir()

    print(f"→ Generiere {len(cards)} Einzelkarten in {OUT_DIR} …")

    for idx, card in enumerate(cards, start=1):
        img = draw_card(card, fonts)

        # ------------------------------
        # 1) Standard: Kategorie-Verzeichnis
        # ------------------------------
        category = slugify(card.get("category") or "uncategorized")
        category_dir = os.path.join(OUT_DIR, category)
        os.makedirs(category_dir, exist_ok=True)

        # ------------------------------
        # 2) Extra-Verzeichnisse aus Option 4
        # ------------------------------

        # card_type
        card_type = slugify(card.get("card_type") or "unknown_type")
        card_type_dir = os.path.join(OUT_DIR, "_card_type", card_type)
        os.makedirs(card_type_dir, exist_ok=True)

        # effect_type
        effect_type = slugify(card.get("effect_type") or "none")
        effect_type_dir = os.path.join(OUT_DIR, "_effect_type", effect_type)
        os.makedirs(effect_type_dir, exist_ok=True)

        # play_phase
        play_phase = slugify(card.get("play_phase") or "any")
        play_phase_dir = os.path.join(OUT_DIR, "_play_phase", play_phase)
        os.makedirs(play_phase_dir, exist_ok=True)

        # rarity
        rarity = slugify(card.get("rarity") or "common")
        rarity_dir = os.path.join(OUT_DIR, "_rarity", rarity)
        os.makedirs(rarity_dir, exist_ok=True)

        # free / cost
        is_free = card.get("is_free_card", False)
        free_folder = "free" if is_free else "cost"
        cost_dir = os.path.join(OUT_DIR, "_cost", free_folder)
        os.makedirs(cost_dir, exist_ok=True)

        # ------------------------------
        # Dateiname
        # ------------------------------
        slug = slugify(card.get("id") or card.get("title") or f"card_{idx}")
        filename = f"{idx:03d}_{slug}.png"

        # ------------------------------
        # Ausgabe in alle relevanten Ordner schreiben
        # ------------------------------
        paths = [
            os.path.join(category_dir, filename),
            os.path.join(card_type_dir, filename),
            os.path.join(effect_type_dir, filename),
            os.path.join(play_phase_dir, filename),
            os.path.join(rarity_dir, filename),
            os.path.join(cost_dir, filename)
        ]

        for out_path in paths:
            img.save(out_path, format="PNG", dpi=(DPI, DPI))

        print(f"  ✓ {category}/{filename} → extra folders included")

def generate_cards_old(json_path: str) -> None:
    cards = load_cards(json_path)
    fonts = get_fonts()
    ensure_output_dir()

    print(f"→ Generiere {len(cards)} Einzelkarten in {OUT_DIR} …")
    for idx, card in enumerate(cards, start=1):
        img = draw_card(card, fonts)

        category = slugify(card.get("category") or "uncategorized")
        category_dir = os.path.join(OUT_DIR, category)
        os.makedirs(category_dir, exist_ok=True)

        slug = slugify(card.get("id") or card.get("title") or f"card_{idx}")
        filename = f"{idx:03d}_{slug}.png"
        out_path = os.path.join(category_dir, filename)

        img.save(out_path, format="PNG", dpi=(DPI, DPI))
        print(f"  ✓ {category}/{filename}")


# ---------------------------------------------------------------------------
# US-Letter Druckbögen (3x3 Vorderseiten)
# ---------------------------------------------------------------------------

def generate_pages() -> None:
    """
    Erzeugt US-Letter Seiten (8.5x11") mit 3x3 Karten pro Seite.

    Karten:
      - Breite: 60 mm
      - Höhe: 85 mm
      - Abstand zwischen Karten: 6 mm (horizontal & vertikal)

    Ränder (Letter):
      - links/rechts: 12 mm
      - oben/unten : 6 mm
    """
    ensure_output_dir()
    card_files = []
    for root, dirs, files in os.walk(OUT_DIR):
        for f in files:
            if f.lower().endswith(".png"):
                full = os.path.join(root, f).lower()

                # Seite/Back ausschließen (ALLE Varianten)
                if "/page_" in full or "\\page_" in full:
                    continue
                if "/back_" in full or "\\back_" in full:
                    continue

                # nur echte Karten behalten
                card_files.append(os.path.join(root, f))

    card_files = sorted(card_files)

    if not card_files:
        print("Keine Kartenbilder zum Setzen der Seiten gefunden.")
        return

    per_page = 9  # 3x3 Karten pro Seite
    pages = math.ceil(len(card_files) / per_page)

    print(f"→ Erzeuge {pages} Letter-Druckbogen(e) …")

    # Kartengrid-Ausmaße in Pixel berechnen
    total_cards_w = 2 * CARD_W + 2.5 * CARD_GAP
    total_cards_h = 5 * CARD_H + 2.5 * CARD_GAP

    # Feste Ränder
    margin_x = MARGIN_LEFT
    margin_y = MARGIN_TOP

    for page_index in range(pages):
        subset = card_files[page_index * per_page:(page_index + 1) * per_page]

        page_img = Image.new("RGB", (PAGE_W, PAGE_H), "white")

        # Positionen für 3x3 Raster berechnen
        positions: List[tuple[int, int]] = []
        for row in range(3):
            for col in range(3):
                x = margin_x + col * (CARD_W + CARD_GAP)
                y = margin_y + row * (CARD_H + CARD_GAP)
                positions.append((x, y))

        for (filename, (x, y)) in zip(subset, positions):
            card_img = Image.open(filename).convert("RGB")
            if card_img.size != (CARD_W, CARD_H):
                card_img = card_img.resize((CARD_W, CARD_H), Image.LANCZOS)
            page_img.paste(card_img, (x, y))

        out_page_name = f"page_{page_index + 1:02d}.png"
        out_page_path = os.path.join(OUT_DIR, out_page_name)
        page_img.save(out_page_path, format="PNG", dpi=(DPI, DPI))

        pdf_path = out_page_path.replace(".png", ".pdf")
        save_png_as_pdf_letter(out_page_path, pdf_path)

        print(f"  ✓ {out_page_name}")


# ---------------------------------------------------------------------------
# Rückseiten
# ---------------------------------------------------------------------------

def build_round_mask(w: int, h: int, radius_px: int) -> Image.Image:
    mask = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((0, 0, w, h), radius_px, fill=255)
    return mask


def render_single_back(back_img: Image.Image, accent_color: str) -> Image.Image:
    """Gibt eine fertige Rückseitenkarte (mit runden Ecken + Rahmen) zurück."""
    card = Image.new("RGBA", (CARD_W, CARD_H), (255, 255, 255, 255))

    # Rundungsradius wie Vorderseite
    radius = int(min(CARD_W, CARD_H) * 0.06)

        # Maske
    # identische Innenränder wie die Vorderseite
    inner_left   = mm_to_px(PANEL_MARGIN_LEFT_MM)
    inner_top    = mm_to_px(PANEL_MARGIN_TOP_MM)
    inner_right  = CARD_W - mm_to_px(PANEL_MARGIN_RIGHT_MM)
    inner_bottom = CARD_H - mm_to_px(PANEL_MARGIN_BOTTOM_MM)

    # Horizontal: 4 mm nach links, +6 mm Breite
    inner_left -= mm_to_px(1)
    inner_right += mm_to_px(1)

    # Vertikal: 3 mm nach oben, +5 mm Höhe
    inner_top -= mm_to_px(2)
    inner_bottom += mm_to_px(2)

    inner_w = inner_right - inner_left
    inner_h = inner_bottom - inner_top

    # identische Panel-Maske
    mask = build_round_mask(inner_w, inner_h, radius)

    # Back einfugen (beschnitten)
    back_resized = back_img.resize((inner_w, inner_h), Image.LANCZOS)
    card.paste(back_resized, (inner_left, inner_top), mask)

    # Rahmen zeichnen
    draw = ImageDraw.Draw(card)
    border_width = mm_to_px(1)  # ~1 mm Rahmen
    draw.rounded_rectangle(
        (border_width // 2, border_width // 2,
         CARD_W - border_width // 2, CARD_H - border_width // 2),
        radius,
        outline=accent_color,
        width=border_width
    )

    return card


def generate_back_pages() -> None:
    """Erzeugt 3x3 Rückseiten pro Back-Typ im Letter-Format."""
    print("→ Generiere Rückseiten…")

    BACK_DIR = os.path.join(BASE_DIR, "backs")
    if not os.path.isdir(BACK_DIR):
        print("  ⚠ Kein backs/-Verzeichnis gefunden, überspringe Rückseiten.")
        return

    back_files = [f for f in os.listdir(BACK_DIR)
                  if f.lower().endswith(".png")]

    if not back_files:
        print("  ⚠ Keine PNG-Dateien in backs/ gefunden.")
        return

    OUT = os.path.join(BASE_DIR, "out_backs")
    os.makedirs(OUT, exist_ok=True)

    for back in back_files:
        print(f"  • {back}")

        # Kategorie-Akzent aus Dateinamen ableiten (optional)
        name = os.path.splitext(back)[0].upper()
        accent = CATEGORY_COLORS.get(name, DEFAULT_ACCENT)

        page = Image.new("RGB", (PAGE_W, PAGE_H), "white")

        img_back = Image.open(os.path.join(BACK_DIR, back)).convert("RGBA")

        # 3x3 Raster
        for row in range(3):
            for col in range(3):
                x = MARGIN_LEFT + col * (CARD_W + CARD_GAP)
                y = MARGIN_TOP + row * (CARD_H + CARD_GAP)
                ready = render_single_back(img_back, accent)
                page.paste(ready, (x, y), ready)

        out_path = os.path.join(OUT, f"{name.lower()}_page_01.png")
        page.save(out_path, dpi=(DPI, DPI))

        pdf_path = out_path.replace(".png", ".pdf")
        save_png_as_pdf_letter(out_path, pdf_path)

    print("→ Rückseiten fertig.")



def generate_pages_sigel():
    """
    Erzeugt A4 Bögen im SIGEL-Layout (LP799):
    2 Spalten × 5 Reihen, jede Karte 85×55 mm.
    Karten werden beim Einfügen um 90° gedreht.
    """

    ensure_output_dir()
    all_files = sorted(os.listdir(OUT_DIR))
    card_files = [f for f in all_files if f.lower().endswith(".png") and f.startswith("0")]

    if not card_files:
        print("Keine Kartenbilder gefunden.")
        return

    # A4 Maße
    SHEET_W = mm_to_px(210)
    SHEET_H = mm_to_px(297)

    # SIGEL-Stanzmaß
    CARD_PRINT_W = mm_to_px(85)
    CARD_PRINT_H = mm_to_px(55)

    # Offizielle SIGEL-Margins (gemessen)
    LEFT_MARGIN = mm_to_px(15)
    TOP_MARGIN  = mm_to_px(10)
    COL_GAP     = mm_to_px(10)
    ROW_GAP     = mm_to_px(0)

    # Positionsmatrix für 2×5
    positions = []
    for row in range(5):
        y = TOP_MARGIN + row * CARD_PRINT_H
        for col in range(2):
            x = LEFT_MARGIN + col * (CARD_PRINT_W + COL_GAP)
            positions.append((x, y))

    per_page = 10
    pages = math.ceil(len(card_files) / per_page)

    print(f"→ Erzeuge {pages} SIGEL-Druckbogen(e)…")

    for page_idx in range(pages):
        subset = card_files[page_idx*per_page:(page_idx+1)*per_page]
        sheet = Image.new("RGB", (SHEET_W, SHEET_H), "white")

        for (file, pos) in zip(subset, positions):
            img = Image.open(os.path.join(OUT_DIR, file)).convert("RGBA")

            # hier drehen wir ins Querformat
            img = img.rotate(90, expand=True)

            img = img.resize((CARD_PRINT_W, CARD_PRINT_H), Image.LANCZOS)
            sheet.paste(img, pos, img)

        out_path = os.path.join(OUT_DIR, f"sigel_sheet_{page_idx+1:02d}.png")
        sheet.save(out_path, dpi=(DPI, DPI))

        pdf_path = out_path.replace(".png", ".pdf")
        save_png_as_pdf(out_path, pdf_path)

        print(f"  ✓ {out_path}")

    print("→ SIGEL-Druckbogen fertig.")



def generate_back_pages_sigel():
    """
    Erzeugt 2×5 Rückseiten pro Back-Typ für SIGEL LP799 (A4).
    """

    print("→ Generiere SIGEL-Rückseiten…")

    BACK_DIR = os.path.join(BASE_DIR, "backs")
    if not os.path.isdir(BACK_DIR):
        print("  ⚠ Kein backs/-Verzeichnis gefunden.")
        return

    back_files = [f for f in os.listdir(BACK_DIR)
                  if f.lower().endswith(".png")]

    if not back_files:
        print("  ⚠ Keine Rückseien gefunden.")
        return

    OUT = os.path.join(BASE_DIR, "out_backs")
    os.makedirs(OUT, exist_ok=True)

    SHEET_W = mm_to_px(210)
    SHEET_H = mm_to_px(297)
    CARD_PRINT_W = mm_to_px(85)
    CARD_PRINT_H = mm_to_px(55)

    LEFT_MARGIN = mm_to_px(15)
    TOP_MARGIN  = mm_to_px(10)
    COL_GAP     = mm_to_px(10)
    ROW_GAP     = mm_to_px(0)

    positions = []
    for row in range(5):
        y = TOP_MARGIN + row * CARD_PRINT_H
        for col in range(2):
            x = LEFT_MARGIN + col * (CARD_PRINT_W + COL_GAP)
            positions.append((x, y))

    for back in back_files:
        name = os.path.splitext(back)[0].upper()
        accent = CATEGORY_COLORS.get(name, DEFAULT_ACCENT)

        sheet = Image.new("RGB", (SHEET_W, SHEET_H), "white")
        img_back = Image.open(os.path.join(BACK_DIR, back)).convert("RGBA")

        # fertige Rückseitenkarten bauen
        ready_cards = [render_single_back(img_back, accent) for _ in range(10)]

        for c in ready_cards:
            if AUTO_FLIP_BACKSIDE:
                c = c.transpose(Image.ROTATE_180)
            if AUTO_MIRROR_BACKSIDE:
                c = c.transpose(Image.FLIP_LEFT_RIGHT)

            c = rotate_for_sigel(c)
            c = c.resize((CARD_PRINT_W, CARD_PRINT_H), Image.LANCZOS)

        # drehen
        ready_cards = [rotate_for_sigel(c) for c in ready_cards]

        # skalieren
        ready_cards = [
            c.resize((CARD_PRINT_W, CARD_PRINT_H), Image.LANCZOS)
            for c in ready_cards
        ]

        for (pos, card_img) in zip(positions, ready_cards):
            offset_x = pos[0] + mm_to_px(DUPLEX_OFFSET_X_MM)
            offset_y = pos[1] + mm_to_px(DUPLEX_OFFSET_Y_MM)

            sheet.paste(card_img, (offset_x, offset_y), card_img)

        out_path = os.path.join(OUT, f"{name.lower()}_sigel_01.png")
        sheet.save(out_path, dpi=(DPI, DPI))

        pdf_path = out_path.replace(".png", ".pdf")
        save_png_as_pdf(out_path, pdf_path)

        print(f"  ✓ {out_path}")

    print("→ SIGEL Rückseiten fertig.")



def generate_preview_sigel():
    """
    Erzeugt einen Light-Preview-Mode Bogen (A4),
    der nur das SIGEL-Raster (2×5 Karten) zeigt,
    ohne Inhalte – perfekt zum Testen der Margins.
    """

    print("→ Erzeuge SIGEL Light-Preview…")

    SHEET_W = mm_to_px(210)
    SHEET_H = mm_to_px(297)
    CARD_PRINT_W = mm_to_px(85)
    CARD_PRINT_H = mm_to_px(55)

    LEFT_MARGIN = mm_to_px(15)
    TOP_MARGIN  = mm_to_px(10)
    COL_GAP     = mm_to_px(10)
    ROW_GAP     = mm_to_px(0)

    # Duplex-Offsets sichtbar machen
    dx = mm_to_px(DUPLEX_OFFSET_X_MM)
    dy = mm_to_px(DUPLEX_OFFSET_Y_MM)

    sheet = Image.new("RGB", (SHEET_W, SHEET_H), "white")
    draw = ImageDraw.Draw(sheet)

    radius = mm_to_px(4)  # 4 mm Eckradius (SIGEL ähnlich)

    # Raster 2×5
    for row in range(5):
        y = TOP_MARGIN + row * (CARD_PRINT_H) + dy

        for col in range(2):
            x = LEFT_MARGIN + col * (CARD_PRINT_W + COL_GAP) + dx

            draw.rounded_rectangle(
                (x, y, x + CARD_PRINT_W, y + CARD_PRINT_H),
                radius=radius,
                outline=(100, 100, 100),
                width=3
            )

    out_path = os.path.join(OUT_DIR, "sigel_preview.png")
    sheet.save(out_path, dpi=(DPI, DPI))
    print(f"  ✓ {out_path}")

    # optional direkt als PDF
    pdf_path = out_path.replace(".png", ".pdf")
    save_png_as_pdf(out_path, pdf_path)
    print(f"  ✓ {pdf_path}")

    print("→ Light-Preview fertig.")



def generate_duplex_test_sigel():
    """
    Erzeugt Vorder- und Rückseiten eines professionellen Duplex-Testbogens
    für SIGEL LP799 (A4, 2×5 Karten).
    Damit kann man exakt X/Y-Duplex-Offset messen und korrigieren.
    """

    print("→ Erzeuge Duplex-Testbogen…")

    # A4
    SHEET_W = mm_to_px(210)
    SHEET_H = mm_to_px(297)

    # SIGEL-Kartenmaß
    CARD_PRINT_W = mm_to_px(85)
    CARD_PRINT_H = mm_to_px(55)

    LEFT_MARGIN = mm_to_px(15)
    TOP_MARGIN  = mm_to_px(10)
    COL_GAP     = mm_to_px(10)
    ROW_GAP     = mm_to_px(0)

    # Duplex offsets aus Einstellungen
    dx = mm_to_px(DUPLEX_OFFSET_X_MM)
    dy = mm_to_px(DUPLEX_OFFSET_Y_MM)

    radius = mm_to_px(4)

    # Positionen (wie echte SIGEL-Bögen)
    positions = []
    for row in range(5):
        y = TOP_MARGIN + row * (CARD_PRINT_H)
        for col in range(2):
            x = LEFT_MARGIN + col * (CARD_PRINT_W + COL_GAP)
            positions.append((x, y))

    # ---------- FRONT PAGE ----------
    front = Image.new("RGB", (SHEET_W, SHEET_H), "white")
    draw_f = ImageDraw.Draw(front)

    # Mittellinien
    draw_f.line((SHEET_W//2, 0, SHEET_W//2, SHEET_H), fill=(180,180,180), width=1)
    draw_f.line((0, SHEET_H//2, SHEET_W, SHEET_H//2), fill=(180,180,180), width=1)

    # Titel
    title_font = load_font( mm_to_px(6) )
    draw_f.text((mm_to_px(10), mm_to_px(5)),
                "SIGEL Duplex-Test – Vorderseite",
                font=title_font, fill=(0,0,0))

    # Felder
    for idx, (x, y) in enumerate(positions, start=1):
        draw_f.rounded_rectangle(
            (x, y, x + CARD_PRINT_W, y + CARD_PRINT_H),
            radius=radius,
            outline=(0, 0, 0),
            width=2
        )
        # Label in der Mitte des Feldes
        label = f"A{idx}"

        bbox = draw_f.textbbox((0, 0), label, font=title_font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        draw_f.text((x + CARD_PRINT_W/2 - tw/2,
                     y + CARD_PRINT_H/2 - th/2),
                    label, font=title_font, fill=(0,0,0))

    # Export
    front_path = os.path.join(OUT_DIR, "sigel_duplex_front.png")
    front.save(front_path, dpi=(DPI, DPI))
    save_png_as_pdf(front_path, front_path.replace(".png", ".pdf"))

    print(f"  ✓ {front_path}")

    # ---------- BACK PAGE ----------
    back = Image.new("RGB", (SHEET_W, SHEET_H), "white")
    draw_b = ImageDraw.Draw(back)

    draw_b.line((SHEET_W//2, 0, SHEET_W//2, SHEET_H), fill=(180,180,180), width=1)
    draw_b.line((0, SHEET_H//2, SHEET_W, SHEET_H//2), fill=(180,180,180), width=1)

    draw_b.text((mm_to_px(10), mm_to_px(5)),
                "SIGEL Duplex-Test – Rückseite",
                font=title_font, fill=(0,0,0))

    for idx, (x, y) in enumerate(positions, start=1):

        # SIGEL-Drehung + Duplex-Offset
        x2 = x + dx
        y2 = y + dy

        # gedrehter Bereich (rechteck liegt quer!)
        draw_b.rounded_rectangle(
            (x2, y2, x2 + CARD_PRINT_W, y2 + CARD_PRINT_H),
            radius=radius,
            outline=(0, 0, 0),
            width=2
        )

        label = f"A{idx}"
        bbox = draw_b.textbbox((0, 0), label, font=title_font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        draw_b.text((x2 + CARD_PRINT_W/2 - tw/2,
                     y2 + CARD_PRINT_H/2 - th/2),
                    label, font=title_font, fill=(0,0,0))

    back_path = os.path.join(OUT_DIR, "sigel_duplex_back.png")
    back.save(back_path, dpi=(DPI, DPI))
    save_png_as_pdf(back_path, back_path.replace(".png", ".pdf"))

    print(f"  ✓ {back_path}")

    print("→ Duplex-Testbogen fertig.")



def merge_all_pages_to_single_pdf(output_path="all_cards_combined.pdf"):
    merger = PdfMerger()

    # Alle PDFs matching page_XX.pdf sammeln
    pdfs = sorted(glob.glob(os.path.join(OUT_DIR, "page_*.pdf")))

    if not pdfs:
        print("⚠️ Keine Seiten-PDFs gefunden.")
        return

    for pdf in pdfs:
        merger.append(pdf)

    merger.write(os.path.join(OUT_DIR, output_path))
    merger.close()

    print(f"✓ Alle Seiten vereint in: {output_path}")



# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main(argv: List[str]) -> None:
    if len(argv) < 2:
        json_path = CARDS_JSON_DEFAULT
        if not os.path.exists(json_path):
            print("Usage: python3 generate_soc_panic_cards.py cards.json")
            print("cards.json nicht gefunden:", json_path)
            sys.exit(1)
        print(f"Keine JSON angegeben, verwende Standard: {json_path}")
    else:
        json_path = argv[1]

    if LIGHT_PREVIEW_MODE:
        generate_preview_sigel()

    if GENERATE_DUPLEX_TEST:
        generate_duplex_test_sigel()

    generate_cards(json_path)
    #generate_pages_sigel()
    #generate_back_pages_sigel()
    generate_pages()
    generate_back_pages()
    merge_all_pages_to_single_pdf()

if __name__ == "__main__":
    main(sys.argv)
