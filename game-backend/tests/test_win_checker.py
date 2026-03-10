import uuid
from unittest.mock import MagicMock

import pytest

from app.engine.win_checker import (
    check_win,
    get_final_required_stage,
    parse_points_per_stage,
    parse_stages_from_card,
)
from app.models.db_models import GameState, PlayerGameState, Card


def test_parse_stages():
    text = [
        "Stage 5: Lösegeld (Optional)",
        "Stage 4: Cryptotrojaner",
        "Stage 3: Exfil",
        "Stage 2: Backdoor (Optional)",
        "Stage 1: Recon",
        "Stage 0: Infiltration",
    ]
    stages = parse_stages_from_card(text)
    assert len(stages) == 6
    assert stages[0]["index"] == 0
    assert stages[0]["name"] == "Infiltration"
    assert stages[2]["optional"] is True  # Stage 2 is optional
    assert stages[5]["optional"] is True  # Stage 5 is optional


def test_final_required_stage():
    stages = [
        {"index": 0, "name": "Infiltration", "optional": False},
        {"index": 1, "name": "Recon", "optional": False},
        {"index": 2, "name": "Backdoor", "optional": True},
        {"index": 3, "name": "Exfil", "optional": False},
        {"index": 4, "name": "Cryptotrojaner", "optional": False},
        {"index": 5, "name": "Lösegeld", "optional": True},
    ]
    assert get_final_required_stage(stages) == 4


def test_parse_points_per_stage():
    assert parse_points_per_stage("+5 Punkte * Stage") == 5
    assert parse_points_per_stage("+6 Punkte * Stage") == 6
    assert parse_points_per_stage("") == 5  # default


def _make_gs(round_number=1, phase="ACTION", apt_target_card_id="target1", apt_target_stage=0, max_rounds=8):
    gs = MagicMock(spec=GameState)
    gs.round_number = round_number
    gs.phase = phase
    gs.apt_target_card_id = apt_target_card_id
    gs.apt_target_stage = apt_target_stage
    gs.max_rounds = max_rounds
    gs.winner = None
    gs.stats = {"apt_stalled_rounds": 0}
    return gs


def _make_pgs(role="SOC", points=50, switched=False):
    pgs = MagicMock(spec=PlayerGameState)
    pgs.points = points
    pgs.switched_to_apt = switched
    pgs.player = MagicMock()
    pgs.player.role = role
    return pgs


def _make_card(text=None, footer="+5 Punkte * Stage"):
    card = MagicMock()
    card.text = text or [
        "Stage 0: Infiltration",
        "Stage 1: Recon",
        "Stage 2: Backdoor (Optional)",
        "Stage 3: Exfil",
        "Stage 4: Cryptotrojaner",
    ]
    card.footer = footer
    return card


def test_apt_wins_target_completed():
    gs = _make_gs(apt_target_stage=4)
    card = _make_card()
    player_states = [_make_pgs("SOC", 30), _make_pgs("APT", 25)]
    result = check_win(gs, player_states, card)
    assert result is not None
    assert result[0] == "APT"
    assert result[1] == "target_completed"


def test_soc_wins_surviving():
    gs = _make_gs(round_number=8, phase="CLEANUP", apt_target_stage=2)
    card = _make_card()
    player_states = [_make_pgs("SOC", 20), _make_pgs("APT", 15)]
    result = check_win(gs, player_states, card)
    assert result is not None
    assert result[0] == "SOC"
    assert result[1] == "survived_all_rounds"


def test_apt_wins_soc_zero():
    gs = _make_gs(apt_target_stage=1)
    card = _make_card()
    player_states = [_make_pgs("SOC", 0), _make_pgs("APT", 25)]
    result = check_win(gs, player_states, card)
    assert result is not None
    assert result[0] == "APT"
    assert result[1] == "soc_points_zero"


def test_soc_wins_apt_zero():
    gs = _make_gs(apt_target_stage=1)
    card = _make_card()
    player_states = [_make_pgs("SOC", 30), _make_pgs("APT", 0)]
    result = check_win(gs, player_states, card)
    assert result is not None
    assert result[0] == "SOC"
    assert result[1] == "apt_points_zero"


def test_simultaneous_zero_active_player_loses():
    gs = _make_gs(apt_target_stage=1)
    card = _make_card()
    player_states = [_make_pgs("SOC", 0), _make_pgs("APT", 0)]

    # Active player is APT
    result = check_win(gs, player_states, card, active_player_role="APT")
    assert result == ("SOC", "apt_points_zero")

    # Active player is SOC
    result = check_win(gs, player_states, card, active_player_role="SOC")
    assert result == ("APT", "soc_points_zero")


def test_no_win_game_continues():
    gs = _make_gs(round_number=3, apt_target_stage=1)
    card = _make_card()
    player_states = [_make_pgs("SOC", 30), _make_pgs("APT", 15)]
    result = check_win(gs, player_states, card)
    assert result is None
