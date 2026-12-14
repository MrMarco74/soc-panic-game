import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from print_layout import chunk_into_sheets, mirror_for_duplex, sheets_by_category, mm_to_px, scale_factor, bleed_box, render_timeout, chunk_cards_for_render, frame_inset_px


def test_chunk_pads_last_sheet_with_none_to_full_grid():
    cards = [f"c{i}" for i in range(10)]

    sheets = chunk_into_sheets(cards, per_sheet=9)

    assert len(sheets) == 2
    assert sheets[0] == [f"c{i}" for i in range(9)]
    assert sheets[1] == ["c9"] + [None] * 8


def test_mirror_for_duplex_reverses_each_row_horizontally():
    """Beim Wenden ueber die lange Kante liegt Spalte 1 spaeter auf Spalte 3."""
    sheet = ["a", "b", "c", "d", "e", "f", "g", "h", "i"]

    assert mirror_for_duplex(sheet, cols=3) == [
        "c", "b", "a",
        "f", "e", "d",
        "i", "h", "g",
    ]


def test_sheets_by_category_never_mixes_categories_on_one_sheet():
    cards = (
        [{"category": "TOOL", "id": f"t{i}"} for i in range(10)]
        + [{"category": "EVENT", "id": f"e{i}"} for i in range(2)]
    )

    sheets = sheets_by_category(cards, per_sheet=9)

    assert [(cat, len([c for c in s if c])) for cat, s in sheets] == [
        ("TOOL", 9),
        ("TOOL", 1),
        ("EVENT", 2),
    ]
    assert all(len(sheet) == 9 for _, sheet in sheets)


def test_mm_to_px_uses_css_reference_of_96_dpi():
    assert mm_to_px(25.4) == 96.0
    assert round(mm_to_px(63), 3) == 238.110


def test_scale_factor_shrinks_320px_web_card_onto_63mm_poker_card():
    """Das Web-Layout ist auf 320 px Kartenbreite gebaut und wird auf 63 mm skaliert."""
    assert round(scale_factor(63, source_px=320), 4) == 0.7441


def test_scale_factor_is_one_when_source_already_matches_target():
    assert scale_factor(25.4, source_px=96) == 1.0


def test_bleed_box_adds_bleed_on_all_four_sides():
    assert bleed_box(63, 88, bleed_mm=3) == (69, 94)


def test_bleed_box_without_bleed_equals_trim_size():
    assert bleed_box(63, 88, bleed_mm=0) == (63, 88)


def test_render_timeout_scales_with_page_count():
    """Ein 600-Seiten-Auftrag braucht deutlich mehr Zeit als ein einzelner Bogen."""
    assert render_timeout(600) > render_timeout(10)


def test_render_timeout_has_a_floor_for_tiny_jobs():
    assert render_timeout(1) >= 120


def test_render_chunks_stay_within_the_card_limit():
    cards = [{"category": "TOOL", "id": f"t{i}"} for i in range(100)]

    chunks = chunk_cards_for_render(cards, max_cards=45)

    assert [len(c) for c in chunks] == [45, 45, 10]


def test_render_chunks_never_span_two_categories():
    """Ein Block darf keine Kategoriegrenze ueberschreiten, sonst mischt ein Bogen."""
    cards = (
        [{"category": "TOOL", "id": f"t{i}"} for i in range(5)]
        + [{"category": "EVENT", "id": f"e{i}"} for i in range(5)]
    )

    chunks = chunk_cards_for_render(cards, max_cards=45)

    assert [{c["category"] for c in chunk} for chunk in chunks] == [{"TOOL"}, {"EVENT"}]


def test_frame_inset_converts_millimetres_into_the_source_scale():
    """Der Rahmen soll 2 mm von der Schnittkante weg; gerechnet wird in der
    Quellbreite von cards.css, weil die ganze Karte skaliert wird."""
    # 63 mm entsprechen 320 px, also 1 mm = 5.0794 px. Abzueglich des 4 px
    # breiten, transparent geschalteten Rahmens der Karte.
    assert round(frame_inset_px(2, border_px=4, source_px=320, card_mm=63), 3) == 6.159


def test_frame_inset_without_offset_sits_on_the_trim_edge():
    assert frame_inset_px(0, border_px=0, source_px=320, card_mm=63) == 0
