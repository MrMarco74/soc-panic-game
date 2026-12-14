#!/usr/bin/env python3
"""Erzeugt druckfertige PDFs der SOC-PANIC Spielkarten aus den JSON-Daten.

Zwei Profile aus derselben Quelle:

  pnp        A4-Boegen mit 3x3 Karten und Schnittmarken, Rueckseiten fuer
             Duplexdruck gespiegelt. Zum Selberdrucken und Ausschneiden.
  druckerei  Eine Karte pro Seite im Format 69x94 mm (63x88 mm plus 3 mm
             Beschnitt). Direkt bei Druckdienstleistern hochladbar.

Das Kartenlayout kommt unveraendert aus generate_for_web.card_to_html() und
dem Web-Stylesheet cards.css; print.css skaliert es auf Pokerformat.
Gerendert wird mit Chrome im Headless-Modus.
"""

import argparse
import functools
import html
import http.server
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading

from generate_for_web import CATEGORIES, card_to_html
from print_layout import (
    A4_HEIGHT_MM,
    A4_WIDTH_MM,
    BLEED_MM,
    CARD_HEIGHT_MM,
    CARD_WIDTH_MM,
    CARD_BORDER_PX,
    CARDS_PER_SHEET,
    FRAME_INSET_MM,
    SHEET_COLS,
    SHEET_ROWS,
    WEB_CARD_PX,
    bleed_box,
    chunk_cards_for_render,
    frame_inset_px,
    mirror_for_duplex,
    render_timeout,
    scale_factor,
    sheets_by_category,
)

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")
WEB_CSS_DIR = os.path.abspath(
    os.path.join(HERE, "..", "..", "website", "soc-panic", "css")
)

# Icons liegen auf zwei Stapel verteilt: die Kartengrafiken hier, die Symbole
# der Erweiterungskarten (skull, gear, lock ...) nur im PHP-Spiel.
ICON_DIRS = [
    os.path.join(HERE, "images", "icons"),
    os.path.abspath(os.path.join(HERE, "..", "..", "php-site", "public", "icons")),
]

# Rueckseiten-Artwork pro Kategorie (images/backs/).
BACK_IMAGE_MAP = {
    "APT TARGETS": "apt_targets.png",
    "APT TOOLS": "apt_tools.png",
    "EVENT": "event.png",
    "MANAGEMENT": "management.png",
    "DEFENSE": "defense.png",
    # INSIDER teilt sich die Rueckseite mit BUG. Ein eigenes Artwork gibt es
    # nicht: _Archive_/gfx/backsides/insider.png ist byte-identisch mit bug.png.
    "INSIDER": "bug.png",
    "BUG": "bug.png",
    "TOOL": "tool.png",
}

# Kategorie-Icon als Rueckfallebene. Viele Karten aus den Erweiterungsdaten
# verweisen auf Icons, die es in images/icons/ nicht gibt.
CATEGORY_ICON_MAP = {
    "APT TARGETS": "apttarget.png",
    "APT TOOLS": "apttool.png",
    "EVENT": "event.png",
    "MANAGEMENT": "management.png",
    "DEFENSE": "defense.png",
    "INSIDER": "insider.png",
    "BUG": "bug.png",
    "TOOL": "tool.png",
}

# So viele Karten rendert Chrome in einem Durchgang. Ein ganzer Satz in einem
# Dokument sprengt den Speicher, weil Chrome die Seiten in Druckaufloesung
# rasterisiert. Auf knapp bestueckten Rechnern hilft ein kleinerer Wert
# (--chunk-size); Vielfache von 9 vermeiden angebrochene Boegen.
MAX_CARDS_PER_RENDER = 27

# Eckenradius des Kartenrahmens, in der Quellbreite von cards.css.
CARD_RADIUS_PX = 22

# Laenge der Schnittmarken in den Seitenraendern.
CROP_LEN_MM = 4

CHROME_CANDIDATES = [
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
]


# ---------------------------------------------------------------------------
#   Kartendaten laden
# ---------------------------------------------------------------------------


def load_all_cards(data_dir=DATA_DIR):
    """Liest alle Kartendateien aus data/ und gibt sie in Kategoriereihenfolge zurueck."""
    cards = []
    for name in sorted(os.listdir(data_dir)):
        if not name.endswith(".json"):
            continue
        with open(os.path.join(data_dir, name), "r", encoding="utf-8") as handle:
            payload = json.load(handle)
        entries = payload["cards"] if isinstance(payload, dict) else payload
        cards.extend(entries)

    order = {cat: i for i, cat in enumerate(CATEGORIES)}
    known = [c for c in cards if (c.get("category") or "").upper() in order]
    known.sort(key=lambda c: order[(c.get("category") or "").upper()])
    return known


# ---------------------------------------------------------------------------
#   HTML-Bausteine
# ---------------------------------------------------------------------------


def _css_vars(page_w, page_h, extra=None):
    scale = scale_factor(CARD_WIDTH_MM, WEB_CARD_PX)
    src_h = WEB_CARD_PX * CARD_HEIGHT_MM / CARD_WIDTH_MM
    values = {
        "--page-w": f"{page_w}mm",
        "--page-h": f"{page_h}mm",
        "--trim-w": f"{CARD_WIDTH_MM}mm",
        "--trim-h": f"{CARD_HEIGHT_MM}mm",
        "--src-w": f"{WEB_CARD_PX}px",
        "--src-h": f"{src_h:.4f}px",
        "--card-scale": f"{scale:.6f}",
        "--bleed": f"{BLEED_MM}mm",
        "--cols": str(SHEET_COLS),
        "--rows": str(SHEET_ROWS),
        "--crop-len": f"{CROP_LEN_MM}mm",
        "--card-radius": f"{CARD_RADIUS_PX}px",
        "--card-border": f"{CARD_BORDER_PX}px",
        "--frame-inset": "{:.3f}px".format(
            frame_inset_px(FRAME_INSET_MM, CARD_BORDER_PX, WEB_CARD_PX, CARD_WIDTH_MM)
        ),
    }
    values.update(extra or {})
    return "\n".join(f"    {k}: {v};" for k, v in values.items())


def _document(body, page_w, page_h, extra_vars=None):
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<link rel="stylesheet" href="/print.css">
<style>
@page {{
    size: {page_w}mm {page_h}mm;
    margin: 0;
}}
:root {{
{_css_vars(page_w, page_h, extra_vars)}
}}
</style>
</head>
<body>
{body}
</body>
</html>
"""


def _count_pages(document):
    """Seitenzahl aus dem fertigen Dokument, fuer das Chrome-Zeitlimit."""
    return document.count('class="sheet"') + document.count('class="bleed-page')


def merge_asset_dirs(sources):
    """Legt mehrere Asset-Verzeichnisse uebereinander; die erste Quelle gewinnt."""
    merged = {}
    for source in sources:
        path = pathlib.Path(source)
        if not path.is_dir():
            continue
        for entry in sorted(path.iterdir()):
            if entry.is_file():
                merged.setdefault(entry.name, entry)
    return merged


def resolve_icon(card, available):
    """Liefert ein Icon, das wirklich existiert — sonst druckt Chrome ein
    Platzhaltersymbol fuer das fehlende Bild."""
    icon = card.get("icon")
    if icon and icon in available:
        return icon
    fallback = CATEGORY_ICON_MAP.get((card.get("category") or "").upper())
    return fallback if fallback in available else None


def _available_icons():
    return set(merge_asset_dirs(ICON_DIRS))


def _card_cell(card, available_icons=None):
    if card is None:
        return '<div class="print-card is-empty"></div>'
    if available_icons is not None:
        card = dict(card, icon=resolve_icon(card, available_icons))
    return f'<div class="print-card">{card_to_html(card)}</div>'


def _back_cell(category):
    image = BACK_IMAGE_MAP.get(category)
    if not image:
        return '<div class="print-card is-empty"></div>'
    src = f"/images/backs/{html.escape(image)}"
    alt = html.escape(f"{category} Rueckseite")
    return f'<div class="print-card"><img class="print-back" src="{src}" alt="{alt}"></div>'


def _crop_marks(grid_x, grid_y):
    """Schnittmarken an allen Spalten- und Zeilenkanten, ausserhalb der Karten."""
    marks = []
    grid_w = SHEET_COLS * CARD_WIDTH_MM
    grid_h = SHEET_ROWS * CARD_HEIGHT_MM

    for col in range(SHEET_COLS + 1):
        x = grid_x + col * CARD_WIDTH_MM
        for y in (grid_y - CROP_LEN_MM, grid_y + grid_h):
            marks.append(
                f'<div class="crop crop-v" style="left:{x}mm;top:{y}mm"></div>'
            )

    for row in range(SHEET_ROWS + 1):
        y = grid_y + row * CARD_HEIGHT_MM
        for x in (grid_x - CROP_LEN_MM, grid_x + grid_w):
            marks.append(
                f'<div class="crop crop-h" style="left:{x}mm;top:{y}mm"></div>'
            )

    return "\n".join(marks)


# ---------------------------------------------------------------------------
#   Profil 1 — Print and Play
# ---------------------------------------------------------------------------


def build_pnp_html(cards, with_backs=True):
    icons = _available_icons()
    grid_x = (A4_WIDTH_MM - SHEET_COLS * CARD_WIDTH_MM) / 2
    grid_y = (A4_HEIGHT_MM - SHEET_ROWS * CARD_HEIGHT_MM) / 2
    crops = _crop_marks(grid_x, grid_y)

    pages = []
    for category, sheet in sheets_by_category(cards, CARDS_PER_SHEET):
        fronts = "\n".join(_card_cell(c, icons) for c in sheet)
        pages.append(
            f'<div class="sheet">\n'
            f'{crops}\n'
            f'<div class="sheet-grid">\n{fronts}\n</div>\n'
            f'<div class="sheet-label">SOC-PANIC — {html.escape(category)} — Vorderseiten</div>\n'
            f'</div>'
        )

        if not with_backs:
            continue

        # Beim Wenden ueber die lange Kante spiegelt sich jede Zeile.
        backs = "\n".join(
            _back_cell(category) if c else '<div class="print-card is-empty"></div>'
            for c in mirror_for_duplex(sheet, SHEET_COLS)
        )
        pages.append(
            f'<div class="sheet">\n'
            f'<div class="sheet-grid">\n{backs}\n</div>\n'
            f'</div>'
        )

    extra = {"--grid-x": f"{grid_x}mm", "--grid-y": f"{grid_y}mm"}
    return _document("\n".join(pages), A4_WIDTH_MM, A4_HEIGHT_MM, extra)


# ---------------------------------------------------------------------------
#   Profil 2 — Druckerei
# ---------------------------------------------------------------------------


def build_press_html(cards, with_backs=True):
    icons = _available_icons()
    page_w, page_h = bleed_box(CARD_WIDTH_MM, CARD_HEIGHT_MM, BLEED_MM)

    pages = []
    for card in cards:
        pages.append(f'<div class="bleed-page">{_card_cell(card, icons)}</div>')
        if not with_backs:
            continue
        category = (card.get("category") or "").upper()
        image = BACK_IMAGE_MAP.get(category)
        if image:
            src = f"/images/backs/{html.escape(image)}"
            pages.append(
                f'<div class="bleed-page is-back">'
                f'<div class="print-back-wrap">'
                f'<img class="print-back" src="{src}" alt="">'
                f'</div></div>'
            )

    return _document("\n".join(pages), page_w, page_h)


# ---------------------------------------------------------------------------
#   Rendern
# ---------------------------------------------------------------------------


def _build_docroot(target):
    """Legt eine Web-Wurzel an, in der die Pfade aus cards.css aufloesen."""
    os.makedirs(target, exist_ok=True)
    links = {
        "images": os.path.join(HERE, "images"),
        "fonts": os.path.join(HERE, "fonts"),
        "css": WEB_CSS_DIR,
    }
    for name, source in links.items():
        if not os.path.isdir(source):
            raise SystemExit(f"Fehlendes Verzeichnis: {source}")
        link = os.path.join(target, name)
        if not os.path.exists(link):
            os.symlink(source, link)
    # Die Icons kommen aus zwei Verzeichnissen und werden hier zusammengelegt.
    icon_dir = os.path.join(target, "icons")
    os.makedirs(icon_dir, exist_ok=True)
    for name, source in merge_asset_dirs(ICON_DIRS).items():
        link = os.path.join(icon_dir, name)
        if not os.path.exists(link):
            os.symlink(source, link)

    shutil.copy(os.path.join(HERE, "print.css"), os.path.join(target, "print.css"))
    return target


def _serve(docroot):
    """Lokaler HTTP-Server, damit absolute Pfade wie /icons/... aufloesen."""
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    handler = functools.partial(QuietHandler, directory=docroot)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def _find_chrome():
    for name in CHROME_CANDIDATES:
        path = shutil.which(name)
        if path:
            return path
    raise SystemExit(
        "Chrome/Chromium nicht gefunden — bitte eines von: "
        + ", ".join(CHROME_CANDIDATES)
    )


def _is_complete_pdf(path):
    """Ein vollstaendig geschriebenes PDF endet mit der EOF-Marke."""
    if not os.path.exists(path) or os.path.getsize(path) < 1024:
        return False
    with open(path, "rb") as handle:
        handle.seek(-32, os.SEEK_END)
        return b"%%EOF" in handle.read()


def render_pdf(document, out_path, pages=1):
    """Rendert ein HTML-Dokument ueber Chrome Headless in ein PDF."""
    chrome = _find_chrome()
    workdir = tempfile.mkdtemp(prefix="socpanic-print-")
    try:
        docroot = _build_docroot(os.path.join(workdir, "root"))
        page = os.path.join(docroot, "page.html")
        with open(page, "w", encoding="utf-8") as handle:
            handle.write(document)

        server = _serve(docroot)
        port = server.server_address[1]
        os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)

        timeout = render_timeout(pages)
        # Ein Rest aus einem frueheren Lauf duerfte sonst als Erfolg durchgehen.
        if os.path.exists(out_path):
            os.remove(out_path)

        argv = [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            "--no-pdf-header-footer",
            "--run-all-compositor-stages-before-draw",
            # Genug Zeit, damit Hintergrundbilder und Schriften geladen sind.
            "--virtual-time-budget=30000",
            f"--user-data-dir={os.path.join(workdir, 'profile')}",
            f"--print-to-pdf={os.path.abspath(out_path)}",
            f"http://127.0.0.1:{port}/page.html",
        ]

        process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            _, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            # Chrome schreibt das PDF fertig, beendet sich bei grossen Auftraegen
            # aber gelegentlich nicht von selbst. Ein vollstaendiges PDF zaehlt.
            process.kill()
            process.communicate()
            stderr = b""
            if not _is_complete_pdf(out_path):
                raise SystemExit(
                    f"Chrome hat nach {timeout}s kein vollstaendiges PDF geliefert: {out_path}"
                )
        finally:
            server.shutdown()

        if not _is_complete_pdf(out_path):
            sys.stderr.write(stderr.decode("utf-8", "replace"))
            raise SystemExit(f"Chrome hat kein gueltiges PDF erzeugt: {out_path}")
        return out_path
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


# ---------------------------------------------------------------------------
#   CLI
# ---------------------------------------------------------------------------


def _merge_pdfs(parts, out_path):
    """Fuegt die Teil-PDFs zu einer Datei zusammen."""
    if len(parts) == 1:
        shutil.move(parts[0], out_path)
        return out_path

    pdfunite = shutil.which("pdfunite")
    if not pdfunite:
        raise SystemExit(
            "pdfunite fehlt (Paket poppler-utils) — wird zum Zusammenfuegen der "
            "Teil-PDFs gebraucht."
        )
    subprocess.run([pdfunite, *parts, out_path], check=True)
    return out_path


def render_in_chunks(cards, builder, out_path, with_backs, max_cards=MAX_CARDS_PER_RENDER):
    """Rendert die Karten blockweise und fuegt das Ergebnis zu einer PDF zusammen."""
    chunks = chunk_cards_for_render(cards, max_cards)
    workdir = tempfile.mkdtemp(prefix="socpanic-merge-")
    try:
        parts = []
        for index, chunk in enumerate(chunks, start=1):
            document = builder(chunk, with_backs)
            pages = _count_pages(document)
            part = os.path.join(workdir, f"part-{index:03d}.pdf")
            print(
                f"  Block {index}/{len(chunks)}: {len(chunk)} Karten, {pages} Seiten",
                flush=True,
            )
            render_pdf(document, part, pages)
            parts.append(part)

        os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
        return _merge_pdfs(parts, out_path)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(
        description="Erzeugt druckfertige PDFs der SOC-PANIC Spielkarten."
    )
    parser.add_argument(
        "--profile",
        choices=["pnp", "druckerei", "both"],
        default="both",
        help="Ausgabeprofil (default: %(default)s)",
    )
    parser.add_argument(
        "--category",
        action="append",
        help="Nur diese Kategorie drucken, mehrfach angebbar (z.B. --category 'APT TOOLS')",
    )
    parser.add_argument("--out", default="dist", help="Ausgabeverzeichnis (default: %(default)s)")
    parser.add_argument("--data", default=DATA_DIR, help="Verzeichnis mit den Karten-JSONs")
    parser.add_argument(
        "--no-backs", action="store_true", help="Nur Vorderseiten erzeugen"
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=MAX_CARDS_PER_RENDER,
        help="Karten pro Chrome-Durchgang; kleiner senkt den Speicherbedarf "
        "(default: %(default)s)",
    )
    args = parser.parse_args()

    cards = load_all_cards(args.data)
    if args.category:
        wanted = {c.upper() for c in args.category}
        cards = [c for c in cards if (c.get("category") or "").upper() in wanted]
    if not cards:
        raise SystemExit("Keine Karten gefunden.")

    suffix = ""
    if args.category:
        suffix = "-" + "-".join(
            sorted(c.lower().replace(" ", "_") for c in args.category)
        )

    with_backs = not args.no_backs
    jobs = []
    if args.profile in ("pnp", "both"):
        jobs.append(
            (build_pnp_html, os.path.join(args.out, f"soc-panic-pnp{suffix}.pdf"))
        )
    if args.profile in ("druckerei", "both"):
        jobs.append(
            (
                build_press_html,
                os.path.join(args.out, f"soc-panic-druckerei{suffix}.pdf"),
            )
        )

    missing = sorted(
        {
            (c.get("category") or "").upper()
            for c in cards
            if (c.get("category") or "").upper() not in BACK_IMAGE_MAP
        }
    )
    if with_backs and missing:
        print(
            "! Ohne Rueckseiten-Artwork (bleiben leer): " + ", ".join(missing),
            file=sys.stderr,
        )

    icons = _available_icons()
    substituted = sum(
        1 for c in cards if c.get("icon") and c["icon"] not in icons
    )
    if substituted:
        print(
            f"! {substituted} Karten verweisen auf fehlende Icons — es wird das "
            "Kategorie-Icon gedruckt",
            file=sys.stderr,
        )

    print(f"{len(cards)} Karten")
    for builder, out_path in jobs:
        print(f"{os.path.basename(out_path)}:")
        render_in_chunks(cards, builder, out_path, with_backs, args.chunk_size)
        size_kb = os.path.getsize(out_path) // 1024
        print(f"✓ {out_path} ({size_kb} KB)")


if __name__ == "__main__":
    main()




