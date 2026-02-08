import pytest

from app.engine.counter_system import can_counter, find_counter_card, parse_counter_from_footer


def test_parse_konter_edr():
    assert parse_counter_from_footer("Konter: EDR") == "EDR"


def test_parse_konter_purple_team():
    assert parse_counter_from_footer("Konter: Purple Team") == "Purple Team"


def test_parse_konter_keine():
    assert parse_counter_from_footer("Konter: Keine") is None


def test_parse_no_konter():
    assert parse_counter_from_footer("Kosten: 10 Punkte") is None


def test_parse_empty():
    assert parse_counter_from_footer("") is None
    assert parse_counter_from_footer(None) is None


def test_can_counter_with_matching_card():
    hand = [
        {"id": "edr-endpoint-detection-response", "slug": "edr-endpoint-detection-response", "title": "EDR – Endpoint Detection & Response"},
    ]
    assert can_counter(hand, "EDR") is True


def test_can_counter_without_matching_card():
    hand = [
        {"id": "siem-integration", "slug": "siem-integration", "title": "SIEM Integration"},
    ]
    assert can_counter(hand, "EDR") is False


def test_can_counter_by_title():
    hand = [
        {"id": "some-id", "title": "Purple Team Assessment"},
    ]
    assert can_counter(hand, "Purple Team") is True


def test_find_counter_card_found():
    hand = [
        {"id": "edr-endpoint-detection-response", "slug": "edr-endpoint-detection-response", "title": "EDR"},
        {"id": "siem-integration", "slug": "siem-integration", "title": "SIEM"},
    ]
    card = find_counter_card(hand, "EDR")
    assert card is not None
    assert card["id"] == "edr-endpoint-detection-response"


def test_find_counter_card_not_found():
    hand = [
        {"id": "siem-integration", "slug": "siem-integration", "title": "SIEM"},
    ]
    card = find_counter_card(hand, "EDR")
    assert card is None
