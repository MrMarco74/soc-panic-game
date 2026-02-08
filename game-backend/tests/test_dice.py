import pytest

from app.engine.dice import parse_dice_effect, resolve_event_dice, roll_d6


def test_roll_range():
    for _ in range(100):
        val = roll_d6()
        assert 1 <= val <= 6


def test_parse_soc_minus():
    target, pts = parse_dice_effect("SOC -2 Punkte")
    assert target == "SOC"
    assert pts == -2


def test_parse_bonus():
    target, pts = parse_dice_effect("Bonus +6 Punkte")
    assert target == "ACTIVE"
    assert pts == 6


def test_parse_nichts():
    target, pts = parse_dice_effect("Nichts")
    assert target is None
    assert pts == 0


def test_parse_unicode_minus():
    target, pts = parse_dice_effect("SOC \u22122 Punkte")
    assert target == "SOC"
    assert pts == -2


def test_resolve_roll_1():
    dice_effect = {"on_1": "SOC -2 Punkte", "on_normal": "Nichts", "on_6": "Bonus +6 Punkte"}
    result = resolve_event_dice(dice_effect, 1)
    assert result["roll"] == 1
    assert result["target"] == "SOC"
    assert result["points"] == -2


def test_resolve_roll_normal():
    dice_effect = {"on_1": "SOC -2 Punkte", "on_normal": "Nichts", "on_6": "Bonus +6 Punkte"}
    result = resolve_event_dice(dice_effect, 3)
    assert result["roll"] == 3
    assert result["target"] is None
    assert result["points"] == 0


def test_resolve_roll_6():
    dice_effect = {"on_1": "SOC -2 Punkte", "on_normal": "Nichts", "on_6": "Bonus +6 Punkte"}
    result = resolve_event_dice(dice_effect, 6)
    assert result["roll"] == 6
    assert result["target"] == "ACTIVE"
    assert result["points"] == 6
