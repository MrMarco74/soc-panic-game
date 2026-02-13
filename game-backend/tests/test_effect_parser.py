import pytest

from app.engine.effect_parser import (
    CostMultiplier,
    DrawCard,
    NegateNext,
    PointChange,
    SkipTurn,
    parse_card_effects,
)


def test_soc_verliert():
    effects = parse_card_effects(["Das SOC-Team verliert 10 Punkte, da forensische Spuren fehlen."])
    assert any(isinstance(e, PointChange) and e.target == "SOC" and e.amount == -10 for e in effects)


def test_soc_gewinnt():
    effects = parse_card_effects(["Das SOC-Team gewinnt 13 Punkte."])
    assert any(isinstance(e, PointChange) and e.target == "SOC" and e.amount == 13 for e in effects)


def test_apt_erhaelt():
    effects = parse_card_effects(["APT erhält +6 Punkte."])
    assert any(isinstance(e, PointChange) and e.target == "APT" and e.amount == 6 for e in effects)


def test_verdoppelt():
    effects = parse_card_effects(["Die Kosten der aktuellen Runde verdoppeln sich."])
    assert any(isinstance(e, CostMultiplier) and e.factor == 2.0 for e in effects)


def test_runde_aussetzen():
    effects = parse_card_effects(["Das SOC-Team muss eine Runde aussetzen."])
    assert any(isinstance(e, SkipTurn) for e in effects)


def test_ziehe_karte():
    effects = parse_card_effects(["Ziehe eine zusätzliche Karte aus dem Event-Stapel."])
    assert any(isinstance(e, DrawCard) for e in effects)


def test_negiert_bug():
    effects = parse_card_effects(["Negiert den Effekt der nächsten BUG-Karte."])
    # BUG is normalized to INSIDER
    assert any(isinstance(e, NegateNext) and e.card_type == "INSIDER" for e in effects)


def test_fallback_cost():
    effects = parse_card_effects(["Irgendein unbekannter Text."], cost=5)
    assert any(isinstance(e, PointChange) and e.amount == -5 for e in effects)


def test_fallback_negative_cost():
    effects = parse_card_effects(["Irgendein unbekannter Text."], cost=-8)
    assert any(isinstance(e, PointChange) and e.target == "SOC" and e.amount == 8 for e in effects)


def test_multiple_effects():
    effects = parse_card_effects([
        "SOC verliert 3 Punkte.",
        "APT erhält +2 Punkte.",
    ])
    soc_loss = [e for e in effects if isinstance(e, PointChange) and e.target == "SOC"]
    apt_gain = [e for e in effects if isinstance(e, PointChange) and e.target == "APT"]
    assert len(soc_loss) >= 1
    assert len(apt_gain) >= 1
