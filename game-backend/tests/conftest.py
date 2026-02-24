import os
import uuid
from unittest.mock import patch

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import Settings
from app.models.db_models import Base

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://socpanic:socpanic_dev@localhost:5433/socpanic_test",
)

# Use NullPool to avoid connection reuse issues in tests
test_engine = create_async_engine(TEST_DATABASE_URL, echo=False, poolclass=NullPool)
test_session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture(scope="function")
async def db():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with test_session_factory() as session:
        yield session

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
def settings():
    card_data_dir = os.environ.get(
        "CARD_DATA_DIR",
        os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "Scripts", "soc-panic-script", "data",
        ),
    )
    return Settings(
        DATABASE_URL=TEST_DATABASE_URL,
        CARD_DATA_DIR=card_data_dir,
        MAX_ROUNDS=8,
        HAND_LIMIT=7,
        SOC_INCOME=8,
        APT_INCOME=6,
        SOC_STARTING_POINTS=50,
        APT_STARTING_POINTS=10,
        APT_INITIAL_HAND=5,
        SOC_LEAD_TOOLS=3,
    )


@pytest.fixture
def card_data_dir():
    return os.environ.get(
        "CARD_DATA_DIR",
        os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "Scripts", "soc-panic-script", "data",
        ),
    )


@pytest.fixture
def cyrem_data_path(card_data_dir):
    # Try container path first, then local path
    container_path = os.path.join(os.path.dirname(card_data_dir), "cyrem_trainings.json")
    if os.path.exists(container_path):
        return container_path
    return os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        "Scripts", "soc-panic-script", "cyrem_trainings.json",
    )


@pytest.fixture
def mock_dice_roll():
    """Context manager to mock dice rolls to a fixed value."""
    def _mock(value):
        return patch("app.engine.dice.roll_d6", return_value=value)
    return _mock
