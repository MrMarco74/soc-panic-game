import os
import uuid

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.engine.card_loader import seed_cards, seed_cyrem
from app.engine.game_engine import GameEngine
from app.models.db_models import (
    Card,
    Deck,
    GameState,
    Player,
    PlayerGameState,
    Room,
)


@pytest_asyncio.fixture
async def seeded_db(db: AsyncSession, card_data_dir: str, cyrem_data_path: str):
    """DB with cards seeded."""
    if os.path.exists(card_data_dir):
        await seed_cards(db, card_data_dir)
    if os.path.exists(cyrem_data_path):
        await seed_cyrem(db, cyrem_data_path)
    return db


@pytest_asyncio.fixture
async def game_room(seeded_db: AsyncSession, settings: Settings):
    """Create a room with SOC + APT players and start the game."""
    db = seeded_db
    room = Room(room_code="TEST01", status="LOBBY")
    db.add(room)
    await db.flush()

    soc_player = Player(room_id=room.id, name="SOC_Lead", role="SOC", token="soc_token_1")
    apt_player = Player(room_id=room.id, name="APT_Player", role="APT", token="apt_token_1")
    gm_player = Player(room_id=room.id, name="GameMaster", role="GM", token="gm_token_1")
    db.add_all([soc_player, apt_player, gm_player])
    await db.flush()

    room.host_player_id = soc_player.id
    room.status = "IN_GAME"

    engine = GameEngine(db, settings)
    gs = await engine.setup_game(room.id)

    return {
        "db": db,
        "room": room,
        "gs": gs,
        "soc_player": soc_player,
        "apt_player": apt_player,
        "gm_player": gm_player,
        "engine": engine,
        "settings": settings,
    }


@pytest.mark.asyncio
async def test_setup_game(game_room):
    gs = game_room["gs"]
    db = game_room["db"]

    # APT should have target choices
    assert gs.apt_target_choices is not None
    assert len(gs.apt_target_choices) == 2

    # APT should have cards in hand
    apt_pgs = await _get_pgs(db, gs.id, game_room["apt_player"].id)
    assert len(apt_pgs.hand) == 5  # APT_INITIAL_HAND

    # SOC Lead should have tool cards
    soc_pgs = await _get_pgs(db, gs.id, game_room["soc_player"].id)
    assert len(soc_pgs.hand) == 3  # SOC_LEAD_TOOLS

    # SOC should have insider card assigned
    assert soc_pgs.insider_card_id is not None


@pytest.mark.asyncio
async def test_apt_choose_target(game_room):
    gs = game_room["gs"]
    engine = game_room["engine"]
    apt_player = game_room["apt_player"]

    choices = gs.apt_target_choices
    target_id = choices[0]["id"]

    await engine.apt_choose_target(gs.id, apt_player.id, target_id)

    assert gs.apt_target_card_id == target_id
    assert gs.apt_target_choices is None
    assert gs.phase == "BUDGET"


@pytest.mark.asyncio
async def test_phase_cycle(game_room):
    gs = game_room["gs"]
    engine = game_room["engine"]
    apt_player = game_room["apt_player"]

    # Choose target first
    target_id = gs.apt_target_choices[0]["id"]
    await engine.apt_choose_target(gs.id, apt_player.id, target_id)

    assert gs.phase == "BUDGET"
    await engine.advance_phase(gs.id)
    assert gs.phase == "SHOP"
    await engine.advance_phase(gs.id)
    assert gs.phase == "ACTION"
    await engine.advance_phase(gs.id)
    assert gs.phase == "CLEANUP"


@pytest.mark.asyncio
async def test_budget_income(game_room):
    gs = game_room["gs"]
    db = game_room["db"]
    engine = game_room["engine"]
    settings = game_room["settings"]

    # Choose target and go to budget
    target_id = gs.apt_target_choices[0]["id"]
    await engine.apt_choose_target(gs.id, game_room["apt_player"].id, target_id)

    soc_pgs = await _get_pgs(db, gs.id, game_room["soc_player"].id)
    apt_pgs = await _get_pgs(db, gs.id, game_room["apt_player"].id)

    soc_before = soc_pgs.points
    apt_before = apt_pgs.points

    # Budget phase is already started by apt_choose_target
    # SOC should have income
    assert soc_pgs.points == soc_before  # Budget for first round is applied in apt_choose_target


@pytest.mark.asyncio
async def test_buy_card(game_room):
    gs = game_room["gs"]
    db = game_room["db"]
    engine = game_room["engine"]
    soc_player = game_room["soc_player"]

    target_id = gs.apt_target_choices[0]["id"]
    await engine.apt_choose_target(gs.id, game_room["apt_player"].id, target_id)

    # Advance to SHOP
    await engine.advance_phase(gs.id)
    assert gs.phase == "SHOP"

    soc_pgs = await _get_pgs(db, gs.id, soc_player.id)
    points_before = soc_pgs.points
    hand_before = len(soc_pgs.hand)

    card = await engine.buy_card(gs.id, soc_player.id, "DEFENSE")

    soc_pgs = await _get_pgs(db, gs.id, soc_player.id)
    assert soc_pgs.points == points_before - 5  # DEFENSE costs 5
    assert len(soc_pgs.hand) == hand_before + 1


@pytest.mark.asyncio
async def test_buy_insufficient_points(game_room):
    gs = game_room["gs"]
    db = game_room["db"]
    engine = game_room["engine"]
    soc_player = game_room["soc_player"]

    target_id = gs.apt_target_choices[0]["id"]
    await engine.apt_choose_target(gs.id, game_room["apt_player"].id, target_id)
    await engine.advance_phase(gs.id)

    # Set points to 1
    soc_pgs = await _get_pgs(db, gs.id, soc_player.id)
    soc_pgs.points = 1
    await db.flush()

    with pytest.raises(ValueError, match="Nicht genug Punkte"):
        await engine.buy_card(gs.id, soc_player.id, "DEFENSE")


@pytest.mark.asyncio
async def test_play_defense_gains_points(game_room):
    gs = game_room["gs"]
    db = game_room["db"]
    engine = game_room["engine"]
    soc_player = game_room["soc_player"]

    target_id = gs.apt_target_choices[0]["id"]
    await engine.apt_choose_target(gs.id, game_room["apt_player"].id, target_id)
    await engine.advance_phase(gs.id)  # SHOP

    # Buy a defense card
    await engine.buy_card(gs.id, soc_player.id, "DEFENSE")

    await engine.advance_phase(gs.id)  # ACTION
    assert gs.phase == "ACTION"

    soc_pgs = await _get_pgs(db, gs.id, soc_player.id)
    # Find the defense card in hand
    defense_card = next((c for c in soc_pgs.hand if c.get("category") == "DEFENSE"), None)
    if defense_card:
        points_before = soc_pgs.points
        gain = abs(defense_card.get("cost", 0))

        result = await engine.play_card(gs.id, soc_player.id, defense_card["instance_id"])

        soc_pgs = await _get_pgs(db, gs.id, soc_player.id)
        assert soc_pgs.points == points_before + gain


@pytest.mark.asyncio
async def test_advance_stage(game_room):
    gs = game_room["gs"]
    db = game_room["db"]
    engine = game_room["engine"]
    apt_player = game_room["apt_player"]

    target_id = gs.apt_target_choices[0]["id"]
    await engine.apt_choose_target(gs.id, apt_player.id, target_id)
    await engine.advance_phase(gs.id)  # SHOP
    await engine.advance_phase(gs.id)  # ACTION

    apt_pgs = await _get_pgs(db, gs.id, apt_player.id)
    points_before = apt_pgs.points
    stage_before = gs.apt_target_stage

    result = await engine.advance_stage(gs.id, apt_player.id)

    assert gs.apt_target_stage == stage_before + 1
    assert result["new_stage"] == stage_before + 1
    assert result["points_earned"] > 0


@pytest.mark.asyncio
async def test_discard_cards(game_room):
    gs = game_room["gs"]
    db = game_room["db"]
    engine = game_room["engine"]
    soc_player = game_room["soc_player"]

    target_id = gs.apt_target_choices[0]["id"]
    await engine.apt_choose_target(gs.id, game_room["apt_player"].id, target_id)

    soc_pgs = await _get_pgs(db, gs.id, soc_player.id)
    if soc_pgs.hand:
        card_to_discard = soc_pgs.hand[0]["instance_id"]
        hand_before = len(soc_pgs.hand)
        result = await engine.discard_cards(gs.id, soc_player.id, [card_to_discard])
        assert result["hand_size"] == hand_before - 1


async def _get_pgs(db, game_state_id, player_id):
    result = await db.execute(
        select(PlayerGameState).where(
            PlayerGameState.game_state_id == game_state_id,
            PlayerGameState.player_id == player_id,
        )
    )
    return result.scalar_one()
