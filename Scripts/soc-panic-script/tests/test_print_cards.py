import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from generate_for_print import resolve_icon, merge_asset_dirs


def test_resolve_icon_keeps_an_icon_that_exists():
    card = {"category": "EVENT", "icon": "event.png"}

    assert resolve_icon(card, available={"event.png"}) == "event.png"


def test_resolve_icon_falls_back_to_the_category_icon_when_the_file_is_missing():
    """Sonst druckt Chrome ein Platzhaltersymbol fuer das fehlende Bild."""
    card = {"category": "EVENT", "icon": "skull.png"}

    assert resolve_icon(card, available={"event.png"}) == "event.png"


def test_resolve_icon_returns_nothing_when_no_fallback_exists():
    card = {"category": "PLACEHOLDER", "icon": "skull.png"}

    assert resolve_icon(card, available={"event.png"}) is None


def test_merge_asset_dirs_prefers_the_first_source(tmp_path):
    """Die Karten-Icons gewinnen; php-site liefert nur, was dort fehlt."""
    primary = tmp_path / "a"
    fallback = tmp_path / "b"
    primary.mkdir()
    fallback.mkdir()
    (primary / "event.png").write_bytes(b"primary")
    (fallback / "event.png").write_bytes(b"fallback")
    (fallback / "skull.png").write_bytes(b"only-here")

    merged = merge_asset_dirs([primary, fallback])

    assert sorted(merged) == ["event.png", "skull.png"]
    assert merged["event.png"].read_bytes() == b"primary"
    assert merged["skull.png"].read_bytes() == b"only-here"


def test_merge_asset_dirs_skips_sources_that_do_not_exist(tmp_path):
    primary = tmp_path / "a"
    primary.mkdir()
    (primary / "event.png").write_bytes(b"x")

    merged = merge_asset_dirs([primary, tmp_path / "nope"])

    assert sorted(merged) == ["event.png"]
