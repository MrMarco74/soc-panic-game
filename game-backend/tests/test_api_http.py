"""HTTP API endpoint tests using FastAPI TestClient."""

import os

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.database import get_db
from app.engine.card_loader import seed_cards
from app.main import app


@pytest_asyncio.fixture
async def client(db: AsyncSession, settings: Settings):
    """Create test HTTP client with overridden DB dependency."""
    card_dir = settings.CARD_DATA_DIR
    if os.path.exists(card_dir):
        await seed_cards(db, card_dir)

    async def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_health(client: AsyncClient):
    res = await client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_create_room(client: AsyncClient):
    res = await client.post("/api/rooms", json={"name": "TestHost", "role": "SOC"})
    assert res.status_code == 200
    data = res.json()
    assert "room_code" in data
    assert len(data["room_code"]) == 6
    assert "player_id" in data
    assert "token" in data


@pytest.mark.asyncio
async def test_join_room(client: AsyncClient):
    # Create first
    create_res = await client.post("/api/rooms", json={"name": "Host", "role": "SOC"})
    code = create_res.json()["room_code"]

    # Join
    join_res = await client.post(f"/api/rooms/{code}/join", json={"name": "Joiner", "role": "APT"})
    assert join_res.status_code == 200
    assert "player_id" in join_res.json()


@pytest.mark.asyncio
async def test_get_room(client: AsyncClient):
    create_res = await client.post("/api/rooms", json={"name": "Host", "role": "SOC"})
    code = create_res.json()["room_code"]

    res = await client.get(f"/api/rooms/{code}")
    assert res.status_code == 200
    data = res.json()
    assert data["room_code"] == code
    assert len(data["players"]) == 1


@pytest.mark.asyncio
async def test_list_cards(client: AsyncClient):
    res = await client.get("/api/cards")
    assert res.status_code == 200
    data = res.json()
    assert "cards" in data
    assert data["total"] > 0


@pytest.mark.asyncio
async def test_list_cards_filter(client: AsyncClient):
    res = await client.get("/api/cards?category=DEFENSE")
    assert res.status_code == 200
    data = res.json()
    for card in data["cards"]:
        assert card["category"] == "DEFENSE"


@pytest.mark.asyncio
async def test_get_card(client: AsyncClient):
    # Get all cards first
    list_res = await client.get("/api/cards")
    cards = list_res.json()["cards"]
    if cards:
        card_id = cards[0]["id"]
        res = await client.get(f"/api/cards/{card_id}")
        assert res.status_code == 200
        assert res.json()["id"] == card_id


@pytest.mark.asyncio
async def test_get_card_not_found(client: AsyncClient):
    res = await client.get("/api/cards/nonexistent_card_id")
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_join_invalid_role(client: AsyncClient):
    create_res = await client.post("/api/rooms", json={"name": "Host", "role": "SOC"})
    code = create_res.json()["room_code"]

    res = await client.post(f"/api/rooms/{code}/join", json={"name": "Bad", "role": "INVALID"})
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_join_nonexistent_room(client: AsyncClient):
    res = await client.post("/api/rooms/ZZZZZZ/join", json={"name": "Orphan", "role": "SOC"})
    assert res.status_code == 400
