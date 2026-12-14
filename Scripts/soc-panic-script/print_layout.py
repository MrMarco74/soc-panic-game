#!/usr/bin/env python3
"""Layout-Mathematik fuer den Kartendruck (Bogen-Aufteilung, Duplex, Massen)."""

# Pokerformat, der De-facto-Standard fuer Sammelkartenspiele.
CARD_WIDTH_MM = 63
CARD_HEIGHT_MM = 88

# Beschnittzugabe fuer den Druckereiversand.
BLEED_MM = 3

# Sicherheitsabstand: innerhalb dieser Zone darf kein Text stehen.
SAFE_MM = 3

# So weit rueckt der farbige Kartenrahmen von der Schnittkante ab. Genau auf der
# Kante wuerde ihn die Schnitttoleranz von rund einem halben Millimeter
# ungleichmaessig breit erscheinen lassen.
FRAME_INSET_MM = 2

# Rahmenbreite der Karte in cards.css.
CARD_BORDER_PX = 4

# Print-and-Play-Bogen: 3x3 Karten auf A4 (189x264 mm Nutzflaeche).
SHEET_COLS = 3
SHEET_ROWS = 3
CARDS_PER_SHEET = SHEET_COLS * SHEET_ROWS
A4_WIDTH_MM = 210
A4_HEIGHT_MM = 297

# Breite, auf die das Web-Kartenlayout in cards.css ausgelegt ist.
WEB_CARD_PX = 320


def chunk_into_sheets(cards, per_sheet=CARDS_PER_SHEET):
    """Teilt Karten in volle Boegen; der letzte Bogen wird mit None aufgefuellt."""
    sheets = []
    for start in range(0, len(cards), per_sheet):
        sheet = list(cards[start:start + per_sheet])
        sheet += [None] * (per_sheet - len(sheet))
        sheets.append(sheet)
    return sheets


def mirror_for_duplex(sheet, cols=SHEET_COLS):
    """Spiegelt jede Zeile eines Bogens fuer beidseitigen Druck (Wenden ueber die lange Kante)."""
    mirrored = []
    for start in range(0, len(sheet), cols):
        mirrored.extend(reversed(sheet[start:start + cols]))
    return mirrored


def sheets_by_category(cards, per_sheet=CARDS_PER_SHEET):
    """Gruppiert Karten nach Kategorie und teilt jede Gruppe in eigene Boegen.

    Ein Bogen enthaelt nie zwei Kategorien, damit die gemeinsame Rueckseite passt.
    Rueckgabe: Liste von (kategorie, bogen)-Paaren in Eingabereihenfolge.
    """
    grouped = _group_by_category(cards)

    sheets = []
    for category, group in grouped.items():
        for sheet in chunk_into_sheets(group, per_sheet):
            sheets.append((category, sheet))
    return sheets


def mm_to_px(mm):
    """Millimeter in CSS-Pixel (1 CSS-Zoll = 96 px, unabhaengig von der Druck-DPI)."""
    return mm / 25.4 * 96.0


def scale_factor(target_mm, source_px):
    """Faktor, mit dem eine source_px breite Web-Karte auf target_mm skaliert wird."""
    return mm_to_px(target_mm) / source_px


def bleed_box(width_mm, height_mm, bleed_mm=BLEED_MM):
    """Aussenmass inkl. Beschnitt: der Bleed liegt auf allen vier Seiten an."""
    return (width_mm + 2 * bleed_mm, height_mm + 2 * bleed_mm)


def render_timeout(pages):
    """Grosszuegiges Zeitlimit fuer Chrome, das mit der Seitenzahl waechst.

    Gemessen: rund 5,5 s pro Seite auf einem Buerorechner. Der Faktor 12 laesst
    genug Luft, damit ein voller Kartensatz nicht mitten im Rendern abbricht.
    """
    return max(180, int(12 * pages))


def chunk_cards_for_render(cards, max_cards):
    """Teilt die Karten in Bloecke, die Chrome einzeln rendern kann.

    Ein ganzer Kartensatz in einem Dokument sprengt den Speicher: jede Karte
    traegt ein grosses Hintergrundbild, das beim Drucken voll rasterisiert wird.
    Bloecke enden immer an einer Kategoriegrenze, damit kein Bogen zwei
    Kategorien mischt.
    """
    chunks = []
    for _, group in _group_by_category(cards).items():
        for start in range(0, len(group), max_cards):
            chunks.append(group[start:start + max_cards])
    return chunks


def _group_by_category(cards):
    grouped = {}
    for card in cards:
        grouped.setdefault(card.get("category"), []).append(card)
    return grouped


def frame_inset_px(inset_mm, border_px, source_px, card_mm):
    """Abstand des Kartenrahmens von der Schnittkante, in der Quellbreite.

    Gerechnet wird in Pixeln der Vorlage aus cards.css, weil die ganze Karte
    anschliessend als Ganzes skaliert wird. Der transparent geschaltete
    Originalrahmen zaehlt bereits mit, deshalb wird seine Breite abgezogen.
    """
    return inset_mm * source_px / card_mm - border_px
