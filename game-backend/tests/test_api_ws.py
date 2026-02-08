"""WebSocket API integration tests.

Uses httpx ASGI transport + starlette WebSocket test client for full
end-to-end testing without a running server.
"""

import os
from unittest.mock import patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from starlette.testclient import TestClient

from app.engine.dice import roll_d6
from app.models.schemas import WSMessage
from tests.conftest import test_session_factory


# ── Unit tests ──────────────────────────────────────

def test_dice_roll_range():
    """Basic validation that dice rolls are in range."""
    for _ in range(50):
        val = roll_d6()
        assert 1 <= val <= 6


def test_ws_message_format():
    """Validate WebSocket message format expectations."""
    msg = WSMessage(type="buy_card", data={"category": "DEFENSE"})
    assert msg.type == "buy_card"
    assert msg.data["category"] == "DEFENSE"

    msg2 = WSMessage(type="advance_phase")
    assert msg2.data == {}


# ── Integration tests using httpx ASGI ──────────────

@pytest_asyncio.fixture
async def test_app(db, settings):
    """Create a test FastAPI app with the test database."""
    from app.main import app
    from app.database import get_db

    async def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db

    # Seed cards
    from app.engine.card_loader import seed_cards, seed_cyrem
    data_dir = settings.CARD_DATA_DIR
    if os.path.exists(data_dir):
        await seed_cards(db, data_dir)
    cyrem_path = os.path.join(os.path.dirname(data_dir), "cyrem_trainings.json")
    if os.path.exists(cyrem_path):
        await seed_cyrem(db, cyrem_path)

    yield app

    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def client(test_app):
    """Create httpx AsyncClient."""
    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest_asyncio.fixture
async def game_room(client):
    """Create a room with GM, SOC, and APT players. Returns room info dict."""
    resp = await client.post("/api/rooms", json={"name": "TestGM", "role": "GM"})
    assert resp.status_code == 200
    gm = resp.json()

    resp = await client.post(
        f"/api/rooms/{gm['room_code']}/join",
        json={"name": "TestSOC", "role": "SOC"},
    )
    assert resp.status_code == 200
    soc = resp.json()

    resp = await client.post(
        f"/api/rooms/{gm['room_code']}/join",
        json={"name": "TestAPT", "role": "APT"},
    )
    assert resp.status_code == 200
    apt = resp.json()

    return {
        "room_code": gm["room_code"],
        "gm": gm,
        "soc": soc,
        "apt": apt,
    }


async def test_create_and_join_room(client):
    """Test room creation and joining via REST API."""
    resp = await client.post("/api/rooms", json={"name": "Host", "role": "GM"})
    assert resp.status_code == 200
    data = resp.json()
    assert "room_code" in data
    assert "player_id" in data
    assert "token" in data
    assert len(data["room_code"]) == 6

    resp = await client.post(
        f"/api/rooms/{data['room_code']}/join",
        json={"name": "Player2", "role": "SOC"},
    )
    assert resp.status_code == 200
    join_data = resp.json()
    assert "player_id" in join_data


async def test_start_game(client, game_room):
    """Test starting a game via REST API."""
    resp = await client.post(
        f"/api/rooms/{game_room['room_code']}/start",
        params={"player_id": game_room["gm"]["player_id"]},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "started"


async def test_websocket_connect_and_receive_state(test_app, game_room):
    """Test WebSocket connection and receiving initial state."""
    # Patch the session factory used by WS routes
    with patch("app.api.routes_ws.async_session_factory", test_session_factory):
        sync_client = TestClient(test_app)
        soc = game_room["soc"]
        with sync_client.websocket_connect(
            f"/ws/{game_room['room_code']}/{soc['player_id']}?token={soc['token']}"
        ) as ws:
            msg = ws.receive_json()
            # Could be state_update directly
            assert msg["type"] == "state_update"
            state = msg["data"]
            assert state["room_code"] == game_room["room_code"]
            assert state["my_player"]["name"] == "TestSOC"
            assert state["my_player"]["role"] == "SOC"


async def test_websocket_invalid_token_rejected(test_app, game_room):
    """Test that WebSocket rejects invalid tokens."""
    with patch("app.api.routes_ws.async_session_factory", test_session_factory):
        sync_client = TestClient(test_app)
        soc = game_room["soc"]
        with sync_client.websocket_connect(
            f"/ws/{game_room['room_code']}/{soc['player_id']}?token=INVALID_TOKEN"
        ) as ws:
            msg = ws.receive_json()
            assert msg["type"] == "error"


async def test_websocket_unknown_message_type(test_app, game_room):
    """Test that unknown message types return an error."""
    with patch("app.api.routes_ws.async_session_factory", test_session_factory):
        sync_client = TestClient(test_app)
        soc = game_room["soc"]
        with sync_client.websocket_connect(
            f"/ws/{game_room['room_code']}/{soc['player_id']}?token={soc['token']}"
        ) as ws:
            ws.receive_json()  # initial state
            ws.send_json({"type": "nonexistent_action", "data": {}})
            msg = ws.receive_json()
            assert msg["type"] == "error"


async def test_websocket_pause_resume(test_app, game_room):
    """Test pause/resume via WebSocket."""
    with patch("app.api.routes_ws.async_session_factory", test_session_factory):
        sync_client = TestClient(test_app)
        gm = game_room["gm"]
        with sync_client.websocket_connect(
            f"/ws/{game_room['room_code']}/{gm['player_id']}?token={gm['token']}"
        ) as ws:
            ws.receive_json()  # initial state

            # Pause
            ws.send_json({"type": "pause", "data": {}})
            msg = ws.receive_json()
            assert msg["type"] in ("game_paused", "state_update")

            # Resume
            ws.send_json({"type": "resume", "data": {}})
            msg = ws.receive_json()
            assert msg["type"] in ("game_resumed", "state_update")
