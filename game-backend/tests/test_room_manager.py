import os
import uuid

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.engine.card_loader import seed_cards
from app.rooms.room_manager import (
    create_room,
    disconnect,
    join_room,
    reconnect,
    start_game,
)


@pytest_asyncio.fixture
async def seeded_db(db: AsyncSession):
    card_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        "Scripts", "soc-panic-script", "data",
    )
    if os.path.exists(card_dir):
        await seed_cards(db, card_dir)
    return db


@pytest.mark.asyncio
async def test_create_room(db: AsyncSession):
    code, player_id, token = await create_room(db, "TestHost", "SOC")
    assert len(code) == 6
    assert player_id is not None
    assert token is not None


@pytest.mark.asyncio
async def test_join_room(db: AsyncSession):
    code, _, _ = await create_room(db, "Host", "SOC")
    player_id, token = await join_room(db, code, "Joiner", "APT")
    assert player_id is not None
    assert token is not None


@pytest.mark.asyncio
async def test_max_one_apt(db: AsyncSession):
    code, _, _ = await create_room(db, "Host", "SOC")
    await join_room(db, code, "APT1", "APT")
    with pytest.raises(ValueError, match="APT"):
        await join_room(db, code, "APT2", "APT")


@pytest.mark.asyncio
async def test_max_one_gm(db: AsyncSession):
    code, _, _ = await create_room(db, "Host", "SOC")
    await join_room(db, code, "GM1", "GM")
    with pytest.raises(ValueError, match="GameMaster"):
        await join_room(db, code, "GM2", "GM")


@pytest.mark.asyncio
async def test_max_one_cyrem(db: AsyncSession):
    code, _, _ = await create_room(db, "Host", "SOC")
    await join_room(db, code, "C1", "CYREM")
    with pytest.raises(ValueError, match="CYREM"):
        await join_room(db, code, "C2", "CYREM")


@pytest.mark.asyncio
async def test_max_four_soc(db: AsyncSession):
    code, _, _ = await create_room(db, "SOC1", "SOC")
    await join_room(db, code, "SOC2", "SOC")
    await join_room(db, code, "SOC3", "SOC")
    await join_room(db, code, "SOC4", "SOC")
    with pytest.raises(ValueError, match="SOC"):
        await join_room(db, code, "SOC5", "SOC")


@pytest.mark.asyncio
async def test_start_requires_apt(seeded_db: AsyncSession, settings: Settings):
    db = seeded_db
    code, host_id, _ = await create_room(db, "SOC1", "SOC")
    with pytest.raises(ValueError, match="APT"):
        await start_game(db, code, host_id, settings)


@pytest.mark.asyncio
async def test_start_requires_soc(seeded_db: AsyncSession, settings: Settings):
    db = seeded_db
    code, host_id, _ = await create_room(db, "APT1", "APT")
    with pytest.raises(ValueError, match="SOC"):
        await start_game(db, code, host_id, settings)


@pytest.mark.asyncio
async def test_start_minimum_players(seeded_db: AsyncSession, settings: Settings):
    db = seeded_db
    code, host_id, _ = await create_room(db, "SOC1", "SOC")
    await join_room(db, code, "APT1", "APT")
    await start_game(db, code, host_id, settings)
    # Should succeed without error


@pytest.mark.asyncio
async def test_reconnect_valid_token(db: AsyncSession):
    code, player_id, token = await create_room(db, "Host", "SOC")
    await disconnect(db, code, player_id)
    player = await reconnect(db, code, player_id, token)
    assert player.connected is True


@pytest.mark.asyncio
async def test_reconnect_invalid_token(db: AsyncSession):
    code, player_id, _ = await create_room(db, "Host", "SOC")
    with pytest.raises(ValueError, match="Ungültiger"):
        await reconnect(db, code, player_id, "wrong_token")
