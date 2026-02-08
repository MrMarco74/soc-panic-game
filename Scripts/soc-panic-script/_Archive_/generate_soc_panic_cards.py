#!/usr/bin/env python3
"""
SOC-Panic Card Generator

- Liest Karten aus cards.json
- Rendert Einzelkarten (Vorderseiten) als PNG
- Erzeugt zusätzlich US-Letter-Druckbögen mit 3x3 Karten
- Erzeugt 3x3-Rückseitenseiten pro Back-Typ

Voraussetzungen:
    pip install pillow reportlab PyPDF2

Aufruf:
    python3 generate_soc_panic_cards.py cards.json
"""

import json
import math
import os
import re
import sys
import glob
import shutil
from typing import Any, Dict, List
from typing import Optional

from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.units import mm
from PyPDF2 import PdfMerger
import qrcode

# ---------------------------------------------------------------------------
# Globale Einstellungen
# ---------------------------------------------------------------------------

DPI = 300  # Druckauflösung

# --- CYREM Trainingskarten (70x120 mm) ---
CYREM_CARD_WIDTH_MM = 70
CYREM_CARD_HEIGHT_MM = 120

# Kartengröße (Breite x Höhe in mm)
CARD_WIDTH_MM = 59
CARD_HEIGHT_MM = 91

# LETTER Format
PAGE_WIDTH_MM = 216
PAGE_HEIGHT_MM = 280

# Ränder (Letter/A4)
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
OUT_PDF = os.path.join(BASE_DIR, "out_pdf")
OUT_BACKS_CYREM = os.path.join(BASE_DIR, "out_backs_cyrem")
os.makedirs(OUT_BACKS_CYREM, exist_ok=True)

DEFAULT_MODE = "soc"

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


def save_png_as_pdf_old(png_path: str, pdf_path: str) -> None:
    """
    Konvertiert ein A4-PNG in ein druckstabiles PDF.
    """
    c = canvas.Canvas(pdf_path, pagesize=A4)
    c.drawImage(png_path, 0, 0, width=A4[0], height=A4[1])
    c.showPage()
    c.save()

def save_png_as_pdf(png_path: str, pdf_path: str) -> None:
    # Page size explizit ohne Rand
    page_width  = 210 * mm
    page_height = 297 * mm

    c = canvas.Canvas(pdf_path, pagesize=(page_width, page_height))

    # Bild exakt auf volle Seitengröße zeichnen
    c.drawImage(
        png_path,
        0,
        0,
        width=page_width,
        height=page_height,
        mask='auto'
    )

    c.showPage()
    c.save()

def save_png_as_pdf_letter(png_path: str, pdf_path: str) -> None:
    """
    Konvertiert ein LETTER-PNG in ein druckstabiles PDF.
    """
    c = canvas.Canvas(pdf_path, pagesize=LETTER)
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

CYREM_CARD_W = mm_to_px(CYREM_CARD_WIDTH_MM)
CYREM_CARD_H = mm_to_px(CYREM_CARD_HEIGHT_MM)



def ensure_output_dir() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)


def slugify(text: str) -> str:
    """Einfache Slug-Funktion für Dateinamen."""
    text = (text or "").lower().strip()
    text = (
        text.replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
        .replace("ß", "ss")
    )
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
    "CYREM TRAINING":       "4A6AFF",    # tactical blue
}

DEFAULT_ACCENT = "#F28C28"
TEXT_COLOR = "#F5F7FA"
MUTED_TEXT_COLOR = "#AEB6BF"

# Overlay wäre möglich, aber derzeit aus Performancegründen deaktiviert
OVERLAY_ALPHA = 120  # 0-255 (wird aktuell nicht genutzt)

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

def get_cyrem_fonts() -> Dict[str, ImageFont.FreeTypeFont]:
    """Fontgrößen für 70×120mm Karten."""
    title_size = int(CYREM_CARD_H * 0.040)   # vorher 0.08
    cat_size   = int(CYREM_CARD_H * 0.028)
    body_size  = int(CYREM_CARD_H * 0.020)   # kleiner!
    footer_size= int(CYREM_CARD_H * 0.016)

    return {
        "title": load_font(title_size),
        "category": load_font(cat_size),
        "body": load_font(body_size),
        "footer": load_font(footer_size),
    }

def get_cyrem_back_fonts() -> Dict[str, ImageFont.FreeTypeFont]:
    title_size = int(CYREM_CARD_H * 0.12)
    body_size = int(CYREM_CARD_H * 0.05)

    return {
        "title": load_font(title_size),
        "body": load_font(body_size),
    }


# ---------------------------------------------------------------------------
# Hintergrund
# ---------------------------------------------------------------------------

_BACKGROUND_CACHE: Dict[tuple[int, int], Image.Image] = {}


def load_background_inner(inner_w: int, inner_h: int) -> Image.Image:
    """Hintergrund laden und auf inneren Bereich fitten/croppen (mit Caching)."""
    key = (inner_w, inner_h)
    if key in _BACKGROUND_CACHE:
        return _BACKGROUND_CACHE[key]

    if not os.path.exists(BACKGROUND_PATH):
        bg = Image.new("RGB", (inner_w, inner_h), PANEL_BG_FALLBACK)
        _BACKGROUND_CACHE[key] = bg
        return bg

    bg = Image.open(BACKGROUND_PATH).convert("RGB")
    scale = max(inner_w / bg.width, inner_h / bg.height)
    new_size = (int(bg.width * scale), int(bg.height * scale))
    bg = bg.resize(new_size, Image.LANCZOS)

    left = (bg.width - inner_w) // 2
    top = (bg.height - inner_h) // 2
    bg = bg.crop((left, top, left + inner_w, top + inner_h))
    _BACKGROUND_CACHE[key] = bg
    return bg


def get_background(inner_w: int, inner_h: int) -> Image.Image:
    """Gibt gecachten Hintergrund zurück (pro Kartengröße)."""
    return load_background_inner(inner_w, inner_h).copy()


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
    if isinstance(text_field, list):
        lines = [str(l) for l in text_field]
    else:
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

def build_cyrem_panel(accent_color: str) -> tuple[Image.Image, Dict[str, int]]:
    """
    Baut das Panel für CYREM-Trainingskarten (70x120mm).
    Größer, mehr Textfläche, identisches Layoutprinzip wie SOC-PANIC.
    """
    card = Image.new("RGBA", (CYREM_CARD_W, CYREM_CARD_H), (255, 255, 255, 255))

    # Innenränder
    inner_left = mm_to_px(PANEL_MARGIN_LEFT_MM)
    inner_top = mm_to_px(PANEL_MARGIN_TOP_MM)
    inner_right = CYREM_CARD_W - mm_to_px(PANEL_MARGIN_RIGHT_MM)
    inner_bottom = CYREM_CARD_H - mm_to_px(PANEL_MARGIN_BOTTOM_MM)

    # kleine Offsets wie bei SOC-PANIC
    inner_left -= mm_to_px(2)
    inner_right += mm_to_px(2)
    inner_top -= mm_to_px(3)
    inner_bottom += mm_to_px(3)

    inner_w = inner_right - inner_left
    inner_h = inner_bottom - inner_top

    # Radius etwas größer (visuelle Proportionen)
    radius = int(min(CYREM_CARD_W, CYREM_CARD_H) * 0.07)

    # Hintergrund
    bg = get_background(inner_w, inner_h)

    # Maske
    mask = Image.new("L", (inner_w, inner_h), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle((0, 0, inner_w, inner_h),
                                radius=radius,
                                fill=255)

    # einsetzen
    card.paste(bg, (inner_left, inner_top), mask)

    # Rand
    draw = ImageDraw.Draw(card)
    border_width = max(4, int(min(CYREM_CARD_W, CYREM_CARD_H) * 0.04))
    draw.rounded_rectangle(
        (inner_left, inner_top, inner_right, inner_bottom),
        radius=radius,
        outline=accent_color,
        width=border_width
    )

    return card, {
        "left": inner_left,
        "top": inner_top,
        "right": inner_right,
        "bottom": inner_bottom,
        "width": inner_w,
        "height": inner_h,
        "radius": radius,
        "border_width": border_width,
    }

def build_card_panel(accent_color: str) -> tuple[Image.Image, Dict[str, int]]:
    """
    Baut das komplette Innenpanel einer Karte:
      - erstellt leere 60x85mm Karte (RGBA)
      - berechnet Innenränderdef save_png_as_pdf(png_path: str, pdf_path: str) -> None:
    # Page size explizit ohne Rand
    page_width  = 210 * mm
    page_height = 297 * mm

    c = canvas.Canvas(pdf_path, pagesize=(page_width, page_height))

    # Bild exakt auf volle Seitengröße zeichnen
    c.drawImage(
        png_path,
        0,
        0,
        width=page_width,
        height=page_height,
        mask='auto'
    )

    c.showPage()
    c.save()
      - rendert Hintergrund (mit runder Maske)
      - zeichnet den abgerundeten Rahmen
      - gibt fertiges Card-Image + Panelkoordinaten zurück
    """

    # Leere Grundkarte (RGBA für Transparenz/Komposition)
    card = Image.new("RGBA", (CARD_W, CARD_H), (255, 255, 255, 255))

    # Innenränder der Karte (mm → px)
    inner_left = mm_to_px(PANEL_MARGIN_LEFT_MM)
    inner_top = mm_to_px(PANEL_MARGIN_TOP_MM)
    inner_right = CARD_W - mm_to_px(PANEL_MARGIN_RIGHT_MM)
    inner_bottom = CARD_H - mm_to_px(PANEL_MARGIN_BOTTOM_MM)

    # leichte optische Korrekturen
    inner_left -= mm_to_px(2)
    inner_right += mm_to_px(2)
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

def draw_cyrem_card(card: Dict[str, Any],
                    fonts: Dict[str, ImageFont.FreeTypeFont]) -> Image.Image:

    cat = (card.get("category") or "").upper()
    accent = CATEGORY_COLORS.get(cat, DEFAULT_ACCENT)

    img, panel = build_cyrem_panel(accent)
    draw = ImageDraw.Draw(img)

    # Koordinaten
    inner_margin = int(min(CYREM_CARD_W, CYREM_CARD_H) * 0.06)

    left = panel["left"] + inner_margin
    top = panel["top"] + inner_margin
    right = panel["right"] - inner_margin
    bottom = panel["bottom"] - inner_margin
    width = right - left

    f_title = fonts["title"]
    f_cat = fonts["category"]
    f_body = fonts["body"]
    f_footer = fonts["footer"]

    y = top

    # Kategorie
    draw.text((left, y), "CYREM TRAINING", font=f_cat, fill=accent)
    _, h = text_size(draw, "CYREM TRAINING", f_cat)
    y += h + int(CYREM_CARD_H * 0.02)

    # Titel
    title = card.get("title", "")
    for line in wrap_text(draw, title, f_title, width):
        draw.text((left, y), line, font=f_title, fill=accent)
        _, lh = text_size(draw, line, f_title)
        y += lh + int(CYREM_CARD_H * 0.005)

    y += int(CYREM_CARD_H * 0.02)

    # Body (Szenario & Abschnitte)
    sections = [
        ("Szenario", card.get("scenario", [])),
        ("Lernziele", card.get("learning_goals", [])),
        ("Team-Aktionen", card.get("team_actions", [])),
        ("Moderator", card.get("moderator_actions", [])),
        ("Injects", card.get("injects", [])),
        ("Evaluation", card.get("evaluation", [])),
    ]

    for label, lines in sections:
        # Abschnittstitel
        draw.text((left, y), label, font=f_cat, fill=accent)
        _, lh = text_size(draw, label, f_cat)
        y += lh + int(CYREM_CARD_H * 0.004)

        for content in lines:
            wrapped = wrap_text(draw, content, f_body, width)
            for w in wrapped:
                draw.text((left, y), w, font=f_body, fill=TEXT_COLOR)
                _, bh = text_size(draw, w, f_body)
                y += bh + int(CYREM_CARD_H * 0.003)

        y += int(CYREM_CARD_H * 0.01)

    # Footer ganz unten
    footer = "CYREM – Moderierte Übungskarte"
    _, fh = text_size(draw, footer, f_footer)
    fy = bottom - fh
    draw.text((left, fy), footer, font=f_footer, fill=MUTED_TEXT_COLOR)

    return img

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

    # Icon oben rechtsdef save_png_as_pdf(png_path: str, pdf_path: str) -> None:
    # Page size explizit ohne Rand
    page_width  = 210 * mm
    page_height = 297 * mm

    c = canvas.Canvas(pdf_path, pagesize=(page_width, page_height))

    # Bild exakt auf volle Seitengröße zeichnen
    c.drawImage(
        png_path,
        0,
        0,
        width=page_width,
        height=page_height,
        mask='auto'
    )

    c.showPage()
    c.save()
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
            y += line_h + int(CARD_H * 0.003)

    # Abstand zwischen Titel und Body
    y += int(CARD_H * 0.04)

    # Body-Text
    body_lines_rendered: List[str] = []
    for raw_line in card.get("text", []):
        if not raw_line.strip():
            body_lines_rendered.append("")
            continue
        bullet = raw_line.strip()
        wrapped = wrap_text(draw, bullet, f_body, content_width)
        body_lines_rendered.extend(wrapped)

    # Platz für Footer + Punktkreis freihalten
    bottom_reserved = int(CARD_H * 0.10)
    max_body_y = content_bottom - bottom_reserved

    for line in body_lines_rendered:
        if not line:
            y += int(CARD_H * 0.008)
            continue
        _, line_h = text_size(draw, line, f_body)
        if y + line_h > max_body_y:
            ell = "…"
            draw.text((x, max_body_y), ell, font=f_body, fill=MUTED_TEXT_COLOR)
            break
        draw.text((x, y), line, font=f_body, fill=TEXT_COLOR)
        y += line_h + int(CARD_H * 0.003)

    # Footer unten links
    footer = card.get("footer", "")
    if footer:
        footer_lines = wrap_text(draw, footer, f_footer, int(content_width * 0.65))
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

        draw.ellipse(
            (cx - circle_radius, cy - circle_radius,
             cx + circle_radius, cy + circle_radius),
            outline=accent,
            width=max(3, circle_radius // 6),
        )

        bbox = draw.textbbox((0, 0), points_text, font=f_circle)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]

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

def generate_cyrem_cards(json_path: str) -> None:
    cards = load_cards(json_path)
    fonts = get_cyrem_fonts()
    ensure_output_dir()

    print(f"→ Generiere {len(cards)} CYREM Trainingskarten…")

    for idx, card in enumerate(cards, start=1):
        img = draw_cyrem_card(card, fonts)

        category = slugify(card.get("category") or "cyrem_training")
        out_dir = os.path.join(OUT_DIR, category)
        os.makedirs(out_dir, exist_ok=True)

        slug = slugify(card.get("id") or f"cyrem_{idx}")
        filename = f"CYREM_{idx:03d}_{slug}.png"
        out_path = os.path.join(out_dir, filename)

        img.save(out_path, format="PNG", dpi=(DPI, DPI))
        print(f"  ✓ {filename}")


def generate_cards(json_path: str) -> None:
    cards = load_cards(json_path)
    fonts = get_fonts()
    ensure_output_dir()

    print(f"→ Generiere {len(cards)} Einzelkarten in {OUT_DIR} …")

    tmp_path = os.path.join(OUT_DIR, ".__tmp_card.png")

    for idx, card in enumerate(cards, start=1):
        img = draw_card(card, fonts)

        # 1) Standard: Kategorie-Verzeichnis
        category = slugify(card.get("category") or "uncategorized")
        category_dir = os.path.join(OUT_DIR, category)
        os.makedirs(category_dir, exist_ok=True)

        # 2) Extra-Verzeichnisse
        card_type = slugify(card.get("card_type") or "unknown_type")
        card_type_dir = os.path.join(OUT_DIR, "_card_type", card_type)
        os.makedirs(card_type_dir, exist_ok=True)

        effect_type = slugify(card.get("effect_type") or "none")
        effect_type_dir = os.path.join(OUT_DIR, "_effect_type", effect_type)
        os.makedirs(effect_type_dir, exist_ok=True)

        play_phase = slugify(card.get("play_phase") or "any")
        play_phase_dir = os.path.join(OUT_DIR, "_play_phase", play_phase)
        os.makedirs(play_phase_dir, exist_ok=True)

        rarity = slugify(card.get("rarity") or "common")
        rarity_dir = os.path.join(OUT_DIR, "_rarity", rarity)
        os.makedirs(rarity_dir, exist_ok=True)

        is_free = card.get("is_free_card", False)
        free_folder = "free" if is_free else "cost"
        cost_dir = os.path.join(OUT_DIR, "_cost", free_folder)
        os.makedirs(cost_dir, exist_ok=True)



        # --- NEW: Tool Class Directory (APT_TOOLS)
        tool_class = slugify(card.get("tool_class") or "none")
        tool_class_dir = os.path.join(OUT_DIR, "_tool_class", tool_class)
        os.makedirs(tool_class_dir, exist_ok=True)

        # --- NEW: Requires Target Stage (0–5)
        req_stage = card.get("requires_target_stage")
        # Normalize folder name
        req_stage_folder = f"stage_{req_stage}" if req_stage is not None else "none"
        req_stage_dir = os.path.join(OUT_DIR, "_requires_target_stage", req_stage_folder)
        os.makedirs(req_stage_dir, exist_ok=True)

        # --- NEW: Synergy With (list)
        synergy = card.get("synergy_with", [])
        if isinstance(synergy, list):
            synergy_folders = [slugify(s) for s in synergy]
        else:
            synergy_folders = [slugify(str(synergy))]
        synergy_dirs = []
        for s in synergy_folders:
            d = os.path.join(OUT_DIR, "_synergy_with", s)
            os.makedirs(d, exist_ok=True)
            synergy_dirs.append(d)

        # --- NEW: Dice Effects
        dice = card.get("dice_effect")
        dice_dir = os.path.join(OUT_DIR, "_dice_effect", "yes" if dice else "no")
        os.makedirs(dice_dir, exist_ok=True)



        slug = slugify(card.get("id") or card.get("title") or f"card_{idx}")
        filename = f"{idx:03d}_{slug}.png"

        paths = [
            os.path.join(category_dir, filename),
            os.path.join(card_type_dir, filename),
            os.path.join(effect_type_dir, filename),
            os.path.join(play_phase_dir, filename),
            os.path.join(rarity_dir, filename),
            os.path.join(cost_dir, filename),
            os.path.join(tool_class_dir, filename),
            os.path.join(req_stage_dir, filename),
            os.path.join(dice_dir, filename),
        ]

        # Bild EINMAL als PNG encoden und dann nur noch kopieren → viel schneller
        img.save(
            tmp_path,
            format="PNG",
            dpi=(DPI, DPI),
            optimize=False,
            compress_level=1,  # schnelleres Speichern
        )

        for out_path in paths:
            os.makedirs(os.path.dirname(out_path), exist_ok=True)
            shutil.copy2(tmp_path, out_path)

        print(f"  ✓ {category}/{filename} → extra folders included")

    # temporäre Datei wegräumen
    if os.path.exists(tmp_path):
        os.remove(tmp_path)


def generate_cards_old(json_path: str) -> None:
    """Alte einfache Variante – nur Kategorie-Ordner, ohne Extra-Folder."""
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

        img.save(
            out_path,
            format="PNG",
            dpi=(DPI, DPI),
            optimize=False,
            compress_level=1,
        )
        print(f"  ✓ {category}/{filename}")

def draw_cyrem_backside(accent_color: str = "#4A6AFF") -> Image.Image:
    """
    Zeichnet die CYREM Trainingskarten Rückseite.
    """
    img = build_cyrem_back_panel(accent_color)
    draw = ImageDraw.Draw(img)

    fonts = get_cyrem_back_fonts()
    f_title = fonts["title"]
    f_body = fonts["body"]

    return img



def generate_cyrem_backsides() -> None:
    print("→ Erzeuge CYREM Trainingskarten-Rückseiten…")

    accent = CATEGORY_COLORS.get("CYREM_TRAINING", "#4A6AFF")
    img = draw_cyrem_backside(accent)

    out_path = os.path.join(OUT_BACKS_CYREM, "cyrem_training_back.png")
    img.save(out_path, format="PNG", dpi=(DPI, DPI))

    print(f"  ✓ CYREM Rückseite gespeichert unter: {out_path}")





# ---------------------------------------------------------------------------
# US-Letter Druckbögen (3x3 Vorderseiten)
# ---------------------------------------------------------------------------

def generate_pages() -> None:
    """
    Erzeugt US-Letter Seiten (8.5x11") mit 3x3 Karten pro Seite.
    """

    ensure_output_dir()
    card_files: List[str] = []

    for root, dirs, files in os.walk(OUT_DIR):
        for f in files:
            if f.lower().startswith("_"):
                continue
            if not f.lower().endswith(".png"):
                continue

            # Seite- und Rückseiten-Dateien nach Dateiname filtern
            if f.lower().startswith("page_"):
                continue
            if f.lower().startswith("back_"):
                continue

            full = os.path.join(root, f).lower()

            # Seite/Back ausschließen (ALLE Varianten)
            if "/page_" in full or "\\page_" in full:
                continue
            if "/back_" in full or "\\back_" in full:
                continue

            card_files.append(os.path.join(root, f))

    card_files = sorted(card_files)

    if not card_files:
        print("Keine Kartenbilder zum Setzen der Seiten gefunden.")
        return

    per_page = 9  # 3x3 Karten pro Seite
    pages = math.ceil(len(card_files) / per_page)

    print(f"→ Erzeuge {pages} Letter-Druckbogen(e) …")

    margin_x = MARGIN_LEFT
    margin_y = MARGIN_TOP

    for page_index in range(pages):
        subset = card_files[page_index * per_page:(page_index + 1) * per_page]

        page_img = Image.new("RGB", (PAGE_W, PAGE_H), "white")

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
        out_page_path = os.path.join(OUT_PDF, out_page_name)
        page_img.save(
            out_page_path,
            format="PNG",
            dpi=(DPI, DPI),
            optimize=False,
            compress_level=1,
        )

        pdf_path = out_page_path.replace(".png", ".pdf")
        save_png_as_pdf_letter(out_page_path, pdf_path)

        print(f"  ✓ {out_page_name}")


def generate_pages_p3461() -> None:
    """
    Erzeugt AVERY Zweckform P3461-50 Seiten (A4)
    2 Spalten × 4 Reihen, Labelgröße 85×55 mm.
    Gesamt: 8 Labels pro Blatt.
    
    Karten werden NICHT rotiert (Querformat-Labels = breite 85mm, Höhe 55mm).
    """

    ensure_output_dir()

    # Alle Kartengrafiken sammeln
    card_files: List[str] = []
    for root, dirs, files in os.walk(OUT_DIR):
        for f in files:
            if not f.lower().endswith(".png"):
                continue
            if f.lower().startswith("page_") or f.lower().startswith("back_"):
                continue
            full = os.path.join(root, f)
            card_files.append(full)

    card_files = sorted(card_files)

    if not card_files:
        print("Keine Kartenbilder für P3461 gefunden.")
        return

    # --- AVERY P3461 PARAMETER ---
    SHEET_W = mm_to_px(210)
    SHEET_H = mm_to_px(297)

    LABEL_W = mm_to_px(85)
    LABEL_H = mm_to_px(55)

    LEFT_MARGIN = mm_to_px(17)
    TOP_MARGIN  = mm_to_px(31)

    H_PITCH = mm_to_px(90)
    V_PITCH = mm_to_px(60)

    positions = []
    for row in range(4):       # 4 Reihen untereinander
        for col in range(2):   # 2 Spalten nebeneinander
            x = LEFT_MARGIN + col * H_PITCH
            y = TOP_MARGIN  + row * V_PITCH
            positions.append((x, y))

    cols = 2
    rows = 4
    per_page = cols * rows

    pages = math.ceil(len(card_files) / per_page)
    print(f"→ Erzeuge {pages} Avery P3461 Druckbogen(e)…")

    # Ausgabeordner
    os.makedirs(OUT_PDF, exist_ok=True)

    for page_index in range(pages):
        subset = card_files[page_index * per_page:(page_index + 1) * per_page]

        sheet = Image.new("RGB", (SHEET_W, SHEET_H), "white")

        for (file, pos) in zip(subset, positions):
            card = Image.open(file).convert("RGB")

            # 90° Drehung im Uhrzeigersinn (Hochformat → Querformat)
            card = card.rotate(-90, expand=True)

            # Auf Labelmaß 85×55 mm skalieren
            card = card.resize((LABEL_W, LABEL_H), Image.LANCZOS)

            x, y = pos
            sheet.paste(card, (x, y))

        # PNG speichern
        out_png = os.path.join(OUT_PDF, f"p3461_page_{page_index + 1:02d}.png")
        sheet.save(out_png, dpi=(DPI, DPI), optimize=False, compress_level=1)

        # PDF speichern
        out_pdf = out_png.replace(".png", ".pdf")
        save_png_as_pdf(out_png, out_pdf)

        print(f"  ✓ {out_png}")

    print("→ Avery P3461 fertig.")



def generate_qr_scenario_cards(json_path: str, token_id: str) -> None:
    if not token_id:
        print("❌ Kein token_id gesetzt. Bitte mit --token übergeben.")
        return

    cards = load_cards(json_path)
    fonts = get_fonts()   # nutzt die kleinen Kartenfonts
    ensure_output_dir()

    print(f"→ Erzeuge QR-Szenario-Karten mit TOKEN {token_id} …")

    out_dir = os.path.join(OUT_DIR, "qr_scenarios")
    os.makedirs(out_dir, exist_ok=True)

    for idx, card in enumerate(cards, start=1):
        img = draw_qr_scenario_card(card, fonts, token_id)

        slug = slugify(card.get("id") or f"qr_{idx}")
        filename = f"QRSCEN_{idx:03d}_{slug}.png"
        out_path = os.path.join(out_dir, filename)

        img.save(out_path, format="PNG", dpi=(DPI, DPI))
        print(f"  ✓ {filename}")



def draw_qr_scenario_card(card: Dict[str, Any],
                          fonts: Dict[str, ImageFont.FreeTypeFont],
                          token_id: str) -> Image.Image:

    # Panel + Zeichner
    card_img, panel = build_card_panel(
        CATEGORY_COLORS.get(card["category"], DEFAULT_ACCENT)
    )
    draw = ImageDraw.Draw(card_img)

    # SICHERER INNENABSTAND (gegen Außenrahmen + QR-Rahmen)
    SAFE = 36

    left   = panel["left"]   + SAFE + 12
    right  = panel["right"]  - SAFE
    top    = panel["top"]    + SAFE
    bottom = panel["bottom"] - SAFE
    width  = right - left

    # Fonts
    f_cat    = fonts["category"]
    f_title  = fonts["title"]
    f_body   = fonts["body"]
    f_footer = fonts["footer"]

    y = top

    # ------------ CATEGORY ------------
    cat = card["category"].replace("_", " ")
    draw.text((left, y), cat, font=f_cat,
              fill=CATEGORY_COLORS.get(card["category"], DEFAULT_ACCENT))
    _, h = text_size(draw, cat, f_cat)
    y += h + 6

    # CYREM Icon einfügen
    cyrem_icon = Image.open("icons/cyrem.png").convert("RGBA")

    icon_size = int(CARD_H * 0.1)
    cyrem_icon = cyrem_icon.resize((icon_size, icon_size), Image.LANCZOS)

    icon_x = right - icon_size +12  # rechtsbündig
    icon_y = top - 12                # gleiche Höhe wie Kategorie

    card_img.paste(cyrem_icon, (icon_x, icon_y), cyrem_icon)

    # ------------ TITLE (mit konsistentem Zeilenabstand) ------------
    title = card.get("title", "")
    title_lines = wrap_text(draw, title, f_title, width)

    # Einheitliche Zeilenhöhe = Fontgröße + 15% Padding
    line_height = f_title.size * 0.9

    for line in title_lines:
        draw.text(
            (left, y),
            line,
            font=f_title,
            fill=CATEGORY_COLORS.get(card["category"], DEFAULT_ACCENT)
        )
        y += int(line_height)

    y += SAFE

    # ------------ SZENARIO ------------
    #scenario_lines = card.get("scenario", [])
    #if scenario_lines:
    #    draw.text((left, y), "Szenario:", font=f_cat,
    #              fill=CATEGORY_COLORS.get(card["category"], DEFAULT_ACCENT))
    #    _, sh = text_size(draw, "Szenario:", f_cat)
    #    y += sh + 6

    #    for line in wrap_text(draw, scenario_lines[0], f_body, width + SAFE):
    #        draw.text((left, y), line, font=f_cat, fill=TEXT_COLOR)
    #        _, bh = text_size(draw, line, f_cat)
    #        y += bh + 2

    y += SAFE - 6  # großer Abstand vor QR-Bereich

    # ------------ QR URL ------------
    scenario_id = card.get("id", "unknown")
    qr_url = f"https://soc-panic.de/login?nfc={token_id}&scenario={scenario_id}&tab=tab-cyrem-detail"

    print (f"QR-Code URL: {qr_url}")

    qr = qrcode.QRCode(border=1, box_size=4)
    qr.add_data(qr_url)
    qr.make(fit=True)

    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")

    # QR GRÖSSE: max 50% der Breite → idealer Kompromiss
    qr_size = int(width * 0.65)
    qr_img = qr_img.resize((qr_size, qr_size))

    # ZENTRIERUNG
    qr_x = left + (width - qr_size) // 2
    qr_y = y

    # ------------ MINI-RAHMEN um den QR ------------

    padding = 6
    frame_rect = [
        qr_x - padding,
        qr_y - padding,
        qr_x + qr_size + padding,
        qr_y + qr_size + padding,
    ]

    draw.rounded_rectangle(
        frame_rect,
        radius=10,
        outline=CATEGORY_COLORS.get(card["category"], DEFAULT_ACCENT),
        width=4
    )

    # QR einfügen
    card_img.paste(qr_img, (qr_x, qr_y))

    # ------------ FOOTER (mittig unter QR) ------------
    footer = "Scan to Start Scenario"
    fw, fh = text_size(draw, footer, f_footer)

    # Horizontal exakt zentriert unter dem QR-Frame
    footer_x = frame_rect[0] + (frame_rect[2] - frame_rect[0] - fw) // 2

    # Vertikal: immer direkt unter dem Rahmen + kleiner Abstand
    footer_y = frame_rect[3] + 8

    # UND sicherstellen, dass Footer nicht über bottom hinausragt:
    if footer_y + fh > bottom:
        footer_y = bottom - fh

    draw.text((footer_x, footer_y), footer, font=f_footer, fill=MUTED_TEXT_COLOR)

    return card_img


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

    radius = int(min(CARD_W, CARD_H) * 0.06)

    inner_left = mm_to_px(PANEL_MARGIN_LEFT_MM)
    inner_top = mm_to_px(PANEL_MARGIN_TOP_MM)
    inner_right = CARD_W - mm_to_px(PANEL_MARGIN_RIGHT_MM)
    inner_bottom = CARD_H - mm_to_px(PANEL_MARGIN_BOTTOM_MM)

    inner_left -= mm_to_px(2)
    inner_right += mm_to_px(2)
    inner_top -= mm_to_px(3)
    inner_bottom += mm_to_px(3)

    inner_w = inner_right - inner_left
    inner_h = inner_bottom - inner_top

    mask = build_round_mask(inner_w, inner_h, radius)

    back_resized = back_img.resize((inner_w, inner_h), Image.LANCZOS)
    card.paste(back_resized, (inner_left, inner_top), mask)

    draw = ImageDraw.Draw(card)
    border_width = max(3, int(min(CARD_W, CARD_H) * 0.04))
    #border_width = mm_to_px(1)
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

        name = os.path.splitext(back)[0].upper()
        accent = CATEGORY_COLORS.get(name, DEFAULT_ACCENT)

        page = Image.new("RGB", (PAGE_W, PAGE_H), "white")
        img_back = Image.open(os.path.join(BACK_DIR, back)).convert("RGBA")

        # EINMAL fertige Rückseite rendern und 9× verwenden → viel schneller
        ready = render_single_back(img_back, accent)

        out_path = os.path.join(OUT, f"{name.lower()}_single_backside.png")

        ready.save(
            out_path,
            format="PNG",
            dpi=(DPI, DPI),
            optimize=False,
            compress_level=1,  # schnelleres Speichern
        )

        for row in range(3):
            for col in range(3):
                x = MARGIN_LEFT + col * (CARD_W + CARD_GAP)
                y = MARGIN_TOP + row * (CARD_H + CARD_GAP)
                page.paste(ready, (x, y), ready)

        out_path = os.path.join(OUT, f"{name.lower()}_page_01.png")
        page.save(
            out_path,
            dpi=(DPI, DPI),
            optimize=False,
            compress_level=1,
        )

        pdf_path = out_path.replace(".png", ".pdf")
        save_png_as_pdf_letter(out_path, pdf_path)

    print("→ Rückseiten fertig.")



def generate_pages_p3461_backs() -> None:
    """
    Erzeugt AVERY Zweckform P3461-50 Rückseiten
    pro Kategorie (backs/*.png).
    2×4 Layout, identische Positionen wie Frontside.
    """

    print("→ Erzeuge P3461 Rückseiten…")

    BACK_DIR = os.path.join(BASE_DIR, "backs")
    if not os.path.isdir(BACK_DIR):
        print("  ⚠ Kein backs/-Verzeichnis gefunden.")
        return

    back_files = [f for f in os.listdir(BACK_DIR)
                  if f.lower().endswith(".png")]

    if not back_files:
        print("  ⚠ Keine Rückseiten gefunden.")
        return

    # AVERY-Korrekturwerte (deine finalen Werte)
    SHEET_W = mm_to_px(210)
    SHEET_H = mm_to_px(297)

    LABEL_W = mm_to_px(85)
    LABEL_H = mm_to_px(55)

    LEFT_MARGIN = mm_to_px(17.0)
    TOP_MARGIN  = mm_to_px(31)

    H_PITCH = mm_to_px(90)
    V_PITCH = mm_to_px(60)

    # Positionen wie Vorderseite
    positions = []
    for row in range(4):
        for col in range(2):
            x = LEFT_MARGIN + col * H_PITCH
            y = TOP_MARGIN  + row * V_PITCH
            positions.append((x, y))

    OUT = os.path.join(BASE_DIR, "out_backs_p3461")
    os.makedirs(OUT, exist_ok=True)

    for back in back_files:
        name_no_ext = os.path.splitext(back)[0]
        name_upper = name_no_ext.upper()

        accent = CATEGORY_COLORS.get(name_upper, DEFAULT_ACCENT)

        print(f"  • Rückseite: {name_no_ext}")

        # Original-Back laden
        back_img = Image.open(os.path.join(BACK_DIR, back)).convert("RGBA")

        # Fertige Back-Karte generieren
        ready = render_single_back(back_img, accent)

        # WICHTIG: Identisch zur Front → 90° drehen + crop
        ready = ready.rotate(-90, expand=True)
        ready = ready.crop(ready.getbbox())           # Pixel sauber schneiden
        ready = ready.resize((LABEL_W, LABEL_H), Image.LANCZOS)

        # 8-mal auf dem Bogen platzieren
        sheet = Image.new("RGB", (SHEET_W, SHEET_H), "white")

        for pos in positions:
            x, y = pos
            sheet.paste(ready, (x, y), ready)

        out_png = os.path.join(OUT, f"back_{name_no_ext}_p3461.png")
        sheet.save(out_png, dpi=(DPI, DPI), optimize=False, compress_level=1)

        out_pdf = out_png.replace(".png", ".pdf")
        save_png_as_pdf(out_png, out_pdf)

        print(f"    ✓ {out_png}")

    print("→ P3461 Rückseiten fertig.")



def generate_mixed_backsheet(categories: List[str]) -> None:
    """
    Erzeugt EINEN A4-Bogen (P3461) mit bis zu 8 verschiedenen Kartenrückseiten.
    Reihenfolge = 2x4 Layout:
        1 2
        3 4
        5 6
        7 8

    categories = Liste von bis zu 8 Kategorien (backs/*.png ohne .png)
    """

    print("→ Erzeuge gemischten P3461 Rückseiten-Bogen …")

    BACK_DIR = os.path.join(BASE_DIR, "backs")
    if not os.path.isdir(BACK_DIR):
        print("⚠ Kein backs/-Verzeichnis gefunden.")
        return

    # --- AVERY Werte ---
    SHEET_W = mm_to_px(210)
    SHEET_H = mm_to_px(297)

    LABEL_W = mm_to_px(85)
    LABEL_H = mm_to_px(55)

    LEFT_MARGIN = mm_to_px(17.0)
    TOP_MARGIN  = mm_to_px(31)

    H_PITCH = mm_to_px(90)
    V_PITCH = mm_to_px(60)

    # Positionen wie Front
    positions = []
    for row in range(4):
        for col in range(2):
            x = LEFT_MARGIN + col * H_PITCH
            y = TOP_MARGIN  + row * V_PITCH
            positions.append((x, y))

    # Output-Verzeichnis
    OUT = os.path.join(BASE_DIR, "out_backs_p3461")
    os.makedirs(OUT, exist_ok=True)

    # Neues leeres Blatt
    sheet = Image.new("RGB", (SHEET_W, SHEET_H), "white")

    # Maximal 8
    categories = categories[:8]

    for idx, cat in enumerate(categories):
        pos_x, pos_y = positions[idx]

        back_path = os.path.join(BACK_DIR, f"{cat}.png")
        if not os.path.isfile(back_path):
            print(f"⚠ Datei nicht gefunden: {cat}.png — Slot bleibt leer.")
            continue

        name_upper = cat.upper()
        accent = CATEGORY_COLORS.get(name_upper, DEFAULT_ACCENT)

        back_img = Image.open(back_path).convert("RGBA")
        ready = render_single_back(back_img, accent)

        # 90° drehen + sauber croppen
        ready = ready.rotate(-90, expand=True)
        ready = ready.crop(ready.getbbox())
        ready = ready.resize((LABEL_W, LABEL_H), Image.LANCZOS)

        # Platzieren
        sheet.paste(ready, (pos_x, pos_y), ready)

    # Speichern
    out_png = os.path.join(OUT, "mixed_backsheet_p3461.png")
    sheet.save(out_png, dpi=(DPI, DPI), optimize=False, compress_level=1)

    out_pdf = out_png.replace(".png", ".pdf")
    save_png_as_pdf(out_png, out_pdf)

    print("✓ Gemischter Rückseiten-Bogen fertig.")
    print(f"→ Datei: {out_png}")


def build_cyrem_back_panel(accent_color: str = "#4A6AFF") -> Image.Image:
    """
    Erzeugt die Rückseite einer CYREM-Trainingskarte (70x120mm).
    Hintergrund + fetter Rand + zentrierter 'CYREM TRAINING' Schriftzug.
    """
    card = Image.new("RGBA", (CYREM_CARD_W, CYREM_CARD_H), (255, 255, 255, 255))

    # Innenränder identisch wie bei Front
    inner_left = mm_to_px(PANEL_MARGIN_LEFT_MM) - mm_to_px(2)
    inner_top = mm_to_px(PANEL_MARGIN_TOP_MM) - mm_to_px(3)
    inner_right = CYREM_CARD_W - mm_to_px(PANEL_MARGIN_RIGHT_MM) + mm_to_px(2)
    inner_bottom = CYREM_CARD_H - mm_to_px(PANEL_MARGIN_BOTTOM_MM) + mm_to_px(3)

    inner_w = inner_right - inner_left
    inner_h = inner_bottom - inner_top

    radius = int(min(CYREM_CARD_W, CYREM_CARD_H) * 0.07)
    border_width = max(4, int(min(CYREM_CARD_W, CYREM_CARD_H) * 0.04))

    # Hintergrund
    bg = get_background(inner_w, inner_h)

    # Maske
    mask = Image.new("L", (inner_w, inner_h), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle((0, 0, inner_w, inner_h), radius=radius, fill=255)

    # Hintergrund in Karte einsetzen
    card.paste(bg, (inner_left, inner_top), mask)

    # Außenrand
    draw = ImageDraw.Draw(card)
    draw.rounded_rectangle(
        (inner_left, inner_top, inner_right, inner_bottom),
        radius=radius,
        outline=accent_color,
        width=border_width
    )

    return card

# ---------------------------------------------------------------------------
# SIGEL-Funktionen (unverändert außer PNG-Speed)
# ---------------------------------------------------------------------------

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

    SHEET_W = mm_to_px(210)
    SHEET_H = mm_to_px(297)

    CARD_PRINT_W = mm_to_px(85)
    CARD_PRINT_H = mm_to_px(55)

    LEFT_MARGIN = mm_to_px(15)
    TOP_MARGIN = mm_to_px(10)
    COL_GAP = mm_to_px(10)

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
        subset = card_files[page_idx * per_page:(page_idx + 1) * per_page]
        sheet = Image.new("RGB", (SHEET_W, SHEET_H), "white")

        for (file, pos) in zip(subset, positions):
            img = Image.open(os.path.join(OUT_DIR, file)).convert("RGBA")
            img = img.rotate(90, expand=True)
            img = img.resize((CARD_PRINT_W, CARD_PRINT_H), Image.LANCZOS)
            sheet.paste(img, pos, img)

        out_path = os.path.join(OUT_DIR, f"sigel_sheet_{page_idx + 1:02d}.png")
        sheet.save(
            out_path,
            dpi=(DPI, DPI),
            optimize=False,
            compress_level=1,
        )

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
    TOP_MARGIN = mm_to_px(11)
    COL_GAP = mm_to_px(10)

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

        ready_cards = [render_single_back(img_back, accent) for _ in range(10)]

        # Duplex-Optionen
        processed_cards = []
        for c in ready_cards:
            if AUTO_FLIP_BACKSIDE:
                c = c.transpose(Image.ROTATE_180)
            if AUTO_MIRROR_BACKSIDE:
                c = c.transpose(Image.FLIP_LEFT_RIGHT)
            c = rotate_for_sigel(c)
            c = c.resize((CARD_PRINT_W, CARD_PRINT_H), Image.LANCZOS)
            processed_cards.append(c)

        for (pos, card_img) in zip(positions, processed_cards):
            offset_x = pos[0] + mm_to_px(DUPLEX_OFFSET_X_MM)
            offset_y = pos[1] + mm_to_px(DUPLEX_OFFSET_Y_MM)
            sheet.paste(card_img, (offset_x, offset_y), card_img)

        out_path = os.path.join(OUT, f"{name.lower()}_sigel_01.png")
        sheet.save(
            out_path,
            dpi=(DPI, DPI),
            optimize=False,
            compress_level=1,
        )

        pdf_path = out_path.replace(".png", ".pdf")
        save_png_as_pdf(out_path, pdf_path)

        print(f"  ✓ {out_path}")

    print("→ SIGEL Rückseiten fertig.")


def generate_preview_sigel():
    """
    Erzeugt einen Light-Preview-Mode Bogen (A4),
    der nur das SIGEL-Raster (2×5 Karten) zeigt.
    """

    print("→ Erzeuge SIGEL Light-Preview…")

    SHEET_W = mm_to_px(210)
    SHEET_H = mm_to_px(297)
    CARD_PRINT_W = mm_to_px(85)
    CARD_PRINT_H = mm_to_px(55)

    LEFT_MARGIN = mm_to_px(15)
    TOP_MARGIN = mm_to_px(10)
    COL_GAP = mm_to_px(10)

    dx = mm_to_px(DUPLEX_OFFSET_X_MM)
    dy = mm_to_px(DUPLEX_OFFSET_Y_MM)

    sheet = Image.new("RGB", (SHEET_W, SHEET_H), "white")
    draw = ImageDraw.Draw(sheet)

    radius = mm_to_px(4)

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
    sheet.save(
        out_path,
        dpi=(DPI, DPI),
        optimize=False,
        compress_level=1,
    )
    print(f"  ✓ {out_path}")

    pdf_path = out_path.replace(".png", ".pdf")
    save_png_as_pdf(out_path, pdf_path)
    print(f"  ✓ {pdf_path}")

    print("→ Light-Preview fertig.")


def generate_duplex_test_sigel():
    """
    Erzeugt Vorder- und Rückseiten eines Duplex-Testbogens
    für SIGEL LP799 (A4, 2×5 Karten).
    """

    print("→ Erzeuge Duplex-Testbogen…")

    SHEET_W = mm_to_px(210)
    SHEET_H = mm_to_px(297)
    CARD_PRINT_W = mm_to_px(85)
    CARD_PRINT_H = mm_to_px(55)

    LEFT_MARGIN = mm_to_px(15)
    TOP_MARGIN = mm_to_px(10)
    COL_GAP = mm_to_px(10)

    dx = mm_to_px(DUPLEX_OFFSET_X_MM)
    dy = mm_to_px(DUPLEX_OFFSET_Y_MM)

    radius = mm_to_px(4)

    positions = []
    for row in range(5):
        y = TOP_MARGIN + row * (CARD_PRINT_H)
        for col in range(2):
            x = LEFT_MARGIN + col * (CARD_PRINT_W + COL_GAP)
            positions.append((x, y))

    # FRONT
    front = Image.new("RGB", (SHEET_W, SHEET_H), "white")
    draw_f = ImageDraw.Draw(front)

    draw_f.line((SHEET_W // 2, 0, SHEET_W // 2, SHEET_H), fill=(180, 180, 180), width=1)
    draw_f.line((0, SHEET_H // 2, SHEET_W, SHEET_H // 2), fill=(180, 180, 180), width=1)

    title_font = load_font(mm_to_px(6))
    draw_f.text((mm_to_px(10), mm_to_px(5)),
                "SIGEL Duplex-Test – Vorderseite",
                font=title_font, fill=(0, 0, 0))

    for idx, (x, y) in enumerate(positions, start=1):
        draw_f.rounded_rectangle(
            (x, y, x + CARD_PRINT_W, y + CARD_PRINT_H),
            radius=radius,
            outline=(0, 0, 0),
            width=2
        )
        label = f"A{idx}"
        bbox = draw_f.textbbox((0, 0), label, font=title_font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        draw_f.text((x + CARD_PRINT_W / 2 - tw / 2,
                     y + CARD_PRINT_H / 2 - th / 2),
                    label, font=title_font, fill=(0, 0, 0))

    front_path = os.path.join(OUT_DIR, "sigel_duplex_front.png")
    front.save(
        front_path,
        dpi=(DPI, DPI),
        optimize=False,
        compress_level=1,
    )
    save_png_as_pdf(front_path, front_path.replace(".png", ".pdf"))
    print(f"  ✓ {front_path}")

    # BACK
    back = Image.new("RGB", (SHEET_W, SHEET_H), "white")
    draw_b = ImageDraw.Draw(back)

    draw_b.line((SHEET_W // 2, 0, SHEET_W // 2, SHEET_H), fill=(180, 180, 180), width=1)
    draw_b.line((0, SHEET_H // 2, SHEET_W, SHEET_H // 2), fill=(180, 180, 180), width=1)

    draw_b.text((mm_to_px(10), mm_to_px(5)),
                "SIGEL Duplex-Test – Rückseite",
                font=title_font, fill=(0, 0, 0))

    for idx, (x, y) in enumerate(positions, start=1):
        x2 = x + dx
        y2 = y + dy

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
        draw_b.text((x2 + CARD_PRINT_W / 2 - tw / 2,
                     y2 + CARD_PRINT_H / 2 - th / 2),
                    label, font=title_font, fill=(0, 0, 0))

    back_path = os.path.join(OUT_DIR, "sigel_duplex_back.png")
    back.save(
        back_path,
        dpi=(DPI, DPI),
        optimize=False,
        compress_level=1,
    )
    save_png_as_pdf(back_path, back_path.replace(".png", ".pdf"))

    print(f"  ✓ {back_path}")
    print("→ Duplex-Testbogen fertig.")


# ---------------------------------------------------------------------------
# PDF-Merge
# ---------------------------------------------------------------------------

def merge_all_pages_to_single_pdf(output_path: str = "all_cards_combined.pdf") -> None:
    merger = PdfMerger()

    pdfs = sorted(glob.glob(os.path.join(OUT_DIR, "page_*.pdf")))

    if not pdfs:
        print("⚠️ Keine Seiten-PDFs gefunden.")
        return

    for pdf in pdfs:
        merger.append(pdf)

    out = os.path.join(OUT_DIR, output_path)
    merger.write(out)
    merger.close()

    print(f"✓ Alle Seiten vereint in: {out}")


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main(argv: List[str]) -> None:
    # Standardwerte
    token_id = None
    mode = "soc"   # "soc" oder "cyrem"
    json_path = CARDS_JSON_DEFAULT

    # Argument parsing
    args = argv[1:]
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--mode":
            if i + 1 >= len(args):
                print("Fehler: --mode benötigt ein Argument: soc / cyrem")
                sys.exit(1)
            mode = args[i + 1].lower()
            i += 2

        elif arg == "--token":
            token_id = args[i + 1]
            i += 2

        else:
            # erstes nicht-Option Argument = JSON-Dateipfad
            json_path = arg
            i += 1

    # Datei prüfen
    if not os.path.exists(json_path):
        print("JSON-Datei nicht gefunden:", json_path)
        sys.exit(1)

    print(f"→ Modus: {mode.upper()}")
    print(f"→ JSON:  {json_path}")

    # --- SOC-PANIC Modus ---
    if mode == "soc":
        print("→ Generiere SOC-PANIC Karten…")
        generate_cards(json_path)
        # Hier optional SOC-Backsides:
        # generate_pages_p3461()
        # generate_pages_p3461_backs()

    # --- CYREM Modus ---
    elif mode == "cyrem":
        print("→ Generiere CYREM Trainingskarten…")
        generate_cyrem_cards(json_path)
        generate_cyrem_backsides()

    elif mode == "qr":
        generate_qr_scenario_cards(json_path, token_id)

    else:
        print("Unbekannter Modus:", mode)
        print("Erlaubt: --mode soc | cyrem")
        sys.exit(1)



if __name__ == "__main__":
    main(sys.argv)
