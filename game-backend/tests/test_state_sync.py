import os
import uuid

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import Settings
from app.engine.card_loader import seed_cards
from app.engine.game_engine import GameEngine
from app.models.db_models import Player, Room
from app.ws.state_sync import create_player_view


@pytest_asyncio.fixture
async def game_with_views(db: AsyncSession, settings: Settings):
    """Set up a full game and return room with views for each role."""
    card_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        "Scripts", "soc-panic-script", "data",
    )
    if os.path.exists(card_dir):
        await seed_cards(db, card_dir)

    room = Room(room_code="VIEW01", status="IN_GAME")
    db.add(room)
    await db.flush()

    soc = Player(room_id=room.id, name="SOC1", role="SOC", token="t1")
    apt = Player(room_id=room.id, name="APT1", role="APT", token="t2")
    gm = Player(room_id=room.id, name="GM1", role="GM", token="t3")
    cyrem = Player(room_id=room.id, name="CY1", role="CYREM", token="t4")
    db.add_all([soc, apt, gm, cyrem])
    await db.flush()

    room.host_player_id = soc.id
    engine = GameEngine(db, settings)
    gs = await engine.setup_game(room.id)

    # Choose target
    if gs.apt_target_choices:
        await engine.apt_choose_target(gs.id, apt.id, gs.apt_target_choices[0]["id"])

    # Reload room with relationships
    result = await db.execute(
        select(Room).where(Room.id == room.id).options(
            selectinload(Room.players),
            selectinload(Room.game_state),
        )
    )
    room = result.scalar_one()

    return {"db": db, "room": room, "soc": soc, "apt": apt, "gm": gm, "cyrem": cyrem}


@pytest.mark.asyncio
async def test_soc_cant_see_apt_hand(game_with_views):
    db = game_with_views["db"]
    room = game_with_views["room"]
    soc = game_with_views["soc"]

    view = await create_player_view(db, room, soc)

    # SOC view should not contain APT hand contents
    for p in view["players"]:
        if p["role"] == "APT":
            assert "hand" not in p or p.get("hand") is None


@pytest.mark.asyncio
async def test_soc_sees_obscured_stages(game_with_views):
    db = game_with_views["db"]
    room = game_with_views["room"]
    soc = game_with_views["soc"]

    view = await create_player_view(db, room, soc)

    if view.get("apt_target") and view["apt_target"].get("stages"):
        for stage in view["apt_target"]["stages"]:
            if stage["index"] > 0:
                assert stage["name"] == "???"


@pytest.mark.asyncio
async def test_apt_cant_see_soc_hand(game_with_views):
    db = game_with_views["db"]
    room = game_with_views["room"]
    apt = game_with_views["apt"]

    view = await create_player_view(db, room, apt)

    for p in view["players"]:
        if p["role"] == "SOC":
            assert "hand" not in p or p.get("hand") is None


@pytest.mark.asyncio
async def test_gm_sees_everything(game_with_views):
    db = game_with_views["db"]
    room = game_with_views["room"]
    gm = game_with_views["gm"]

    view = await create_player_view(db, room, gm)

    # GM should see hands for all players
    for p in view["players"]:
        if p["role"] in ("SOC", "APT"):
            assert "hand" in p
            assert isinstance(p["hand"], list)

    # GM should see full target info
    if view.get("apt_target"):
        assert view["apt_target"].get("card_id") is not None


@pytest.mark.asyncio
async def test_cyrem_limited_view(game_with_views):
    db = game_with_views["db"]
    room = game_with_views["room"]
    cyrem = game_with_views["cyrem"]

    view = await create_player_view(db, room, cyrem)

    # CYREM should not see individual hands
    for p in view["players"]:
        if p["role"] in ("SOC", "APT"):
            assert "hand" not in p or p.get("hand") is None
@pytest.mark.asyncio
async def test_is_host_flag(game_with_views):
    db = game_with_views["db"]
    room = game_with_views["room"]
    soc = game_with_views["soc"]
    apt = game_with_views["apt"]

    # SOC is host in game_with_views fixture
    view_soc = await create_player_view(db, room, soc)
    assert view_soc["my_player"]["is_host"] is True

    view_apt = await create_player_view(db, room, apt)
    assert view_apt["my_player"]["is_host"] is False
