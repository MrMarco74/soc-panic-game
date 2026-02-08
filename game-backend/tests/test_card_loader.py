import os

import pytest
import pytest_asyncio
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.engine.card_loader import seed_cards, seed_cyrem
from app.models.db_models import Card, CyremScenario


@pytest.mark.asyncio
async def test_seed_all_cards(db: AsyncSession, card_data_dir: str):
    if not os.path.exists(card_data_dir):
        pytest.skip("Card data directory not found")
    count = await seed_cards(db, card_data_dir)
    assert count > 0

    result = await db.execute(select(func.count()).select_from(Card))
    total = result.scalar()
    assert total >= 50  # At least 50 cards across all categories


@pytest.mark.asyncio
async def test_apt_targets_count(db: AsyncSession, card_data_dir: str):
    if not os.path.exists(card_data_dir):
        pytest.skip("Card data directory not found")
    await seed_cards(db, card_data_dir)

    result = await db.execute(select(func.count()).select_from(Card).where(Card.category == "APT_TARGETS"))
    count = result.scalar()
    assert count >= 6  # At least 6 APT targets


@pytest.mark.asyncio
async def test_apt_tools_have_tool_class(db: AsyncSession, card_data_dir: str):
    if not os.path.exists(card_data_dir):
        pytest.skip("Card data directory not found")
    await seed_cards(db, card_data_dir)

    result = await db.execute(select(Card).where(Card.category == "APT_TOOLS"))
    cards = result.scalars().all()
    assert len(cards) > 0
    for card in cards:
        assert card.tool_class in ("RECON", "LATERAL", "IMPACT"), f"{card.title} missing tool_class"


@pytest.mark.asyncio
async def test_events_have_dice_effects(db: AsyncSession, card_data_dir: str):
    if not os.path.exists(card_data_dir):
        pytest.skip("Card data directory not found")
    await seed_cards(db, card_data_dir)

    result = await db.execute(select(Card).where(Card.category == "EVENT"))
    cards = result.scalars().all()
    assert len(cards) > 0
    for card in cards:
        assert card.dice_effect is not None, f"Event '{card.title}' missing dice_effect"
        assert "on_1" in card.dice_effect


@pytest.mark.asyncio
async def test_defense_negative_costs(db: AsyncSession, card_data_dir: str):
    if not os.path.exists(card_data_dir):
        pytest.skip("Card data directory not found")
    await seed_cards(db, card_data_dir)

    result = await db.execute(select(Card).where(Card.category == "DEFENSE"))
    cards = result.scalars().all()
    assert len(cards) > 0
    for card in cards:
        assert card.cost is not None and card.cost < 0, f"Defense '{card.title}' should have negative cost"


@pytest.mark.asyncio
async def test_insider_free_cards(db: AsyncSession, card_data_dir: str):
    if not os.path.exists(card_data_dir):
        pytest.skip("Card data directory not found")
    await seed_cards(db, card_data_dir)

    result = await db.execute(select(Card).where(Card.category == "INSIDER"))
    cards = result.scalars().all()
    assert len(cards) > 0
    for card in cards:
        assert card.is_free_card is True, f"Insider '{card.title}' should be free"


@pytest.mark.asyncio
async def test_cyrem_scenarios_count(db: AsyncSession, cyrem_data_path: str):
    if not os.path.exists(cyrem_data_path):
        pytest.skip("CYREM data file not found")
    count = await seed_cyrem(db, cyrem_data_path)
    assert count >= 10  # At least 10 scenarios

    result = await db.execute(select(func.count()).select_from(CyremScenario))
    total = result.scalar()
    assert total >= 10


@pytest.mark.asyncio
async def test_idempotent_seed(db: AsyncSession, card_data_dir: str):
    if not os.path.exists(card_data_dir):
        pytest.skip("Card data directory not found")

    count1 = await seed_cards(db, card_data_dir)
    result1 = await db.execute(select(func.count()).select_from(Card))
    total1 = result1.scalar()

    count2 = await seed_cards(db, card_data_dir)
    result2 = await db.execute(select(func.count()).select_from(Card))
    total2 = result2.scalar()

    assert total1 == total2  # No duplicates after second seed
