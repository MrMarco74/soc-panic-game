import random
import secrets
import string
import uuid
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import Settings
from app.engine.game_engine import GameEngine
from app.models.db_models import Player, Room

_settings = Settings()


# Characters for room codes (no ambiguous: 0/O, 1/I/L)
CODE_CHARS = "ABCDEFGHJKMNPQRSTUVWXYZ2345689"


def generate_room_code() -> str:
    return "".join(random.choices(CODE_CHARS, k=6))


def generate_token() -> str:
    return secrets.token_urlsafe(32)


async def create_room(
    db: AsyncSession, host_name: str, host_role: str
) -> tuple[str, uuid.UUID, str]:
    """Create a new room.

    Returns (room_code, player_id, token)
    """
    _validate_role(host_role)

    # Generate unique code
    for _ in range(100):
        code = generate_room_code()
        existing = await db.execute(select(Room).where(Room.room_code == code))
        if not existing.scalar_one_or_none():
            break
    else:
        raise ValueError("Could not generate unique room code")

    room = Room(room_code=code, status="LOBBY")
    db.add(room)
    await db.flush()

    token = generate_token()
    player = Player(
        room_id=room.id,
        name=host_name,
        role=host_role,
        token=token,
    )
    db.add(player)
    await db.flush()

    room.host_player_id = player.id
    await db.commit()

    return code, player.id, token


async def join_room(
    db: AsyncSession, room_code: str, name: str, role: str
) -> tuple[uuid.UUID, str]:
    """Join an existing room.

    Returns (player_id, token)
    """
    _validate_role(role)

    room = await _get_room_by_code(db, room_code)
    if room.status != "LOBBY" and role not in ("SPECTATOR", "GM", "CYREM"):
        raise ValueError("Spiel hat bereits begonnen")

    # Load players
    result = await db.execute(
        select(Player).where(Player.room_id == room.id)
    )
    players = list(result.scalars().all())

    # Enforce role limits
    _check_role_limits(players, role)

    token = generate_token()
    player = Player(
        room_id=room.id,
        name=name,
        role=role,
        token=token,
    )
    db.add(player)
    await db.commit()

    return player.id, token


async def start_game(
    db: AsyncSession, room_code: str, player_id: uuid.UUID, settings: Settings
) -> None:
    """Start the game — requires SOC + APT minimum."""
    room = await _get_room_by_code(db, room_code)

    if room.host_player_id != player_id:
        raise ValueError("Nur der Host kann das Spiel starten")
    if room.status != "LOBBY":
        raise ValueError("Spiel hat bereits begonnen")

    result = await db.execute(select(Player).where(Player.room_id == room.id))
    players = list(result.scalars().all())

    roles = {p.role for p in players}
    has_soc = any(r in ["SOC", "SOC_LLM"] for r in roles)
    has_apt = any(r in ["APT", "APT_LLM"] for r in roles)

    if not has_soc or not has_apt:
        raise ValueError("Mindestens ein SOC- und ein APT-Spieler wird benötigt")

    room.status = "IN_GAME"
    engine = GameEngine(db, settings)
    await engine.setup_game(room.id)


async def reconnect(
    db: AsyncSession, room_code: str, player_id: uuid.UUID, token: str
) -> Player:
    """Reconnect a disconnected player."""
    room = await _get_room_by_code(db, room_code)

    result = await db.execute(
        select(Player).where(
            Player.room_id == room.id,
            Player.id == player_id,
            Player.token == token,
        )
    )
    player = result.scalar_one_or_none()
    if not player:
        raise ValueError("Ungültiger Reconnect-Token")

    player.connected = True
    await db.commit()
    return player


async def disconnect(db: AsyncSession, room_code: str, player_id: uuid.UUID) -> None:
    """Mark player as disconnected."""
    room = await _get_room_by_code(db, room_code)
    result = await db.execute(
        select(Player).where(Player.room_id == room.id, Player.id == player_id)
    )
    player = result.scalar_one_or_none()
    if player:
        player.connected = False
        await db.commit()


async def get_room_with_players(db: AsyncSession, room_code: str) -> Room:
    """Get room with players loaded."""
    result = await db.execute(
        select(Room).where(Room.room_code == room_code).options(
            selectinload(Room.players),
            selectinload(Room.game_state)
        )
    )
    room = result.scalar_one_or_none()
    if not room:
        raise ValueError("Raum nicht gefunden")
    return room


async def _get_room_by_code(db: AsyncSession, room_code: str) -> Room:
    result = await db.execute(select(Room).where(Room.room_code == room_code))
    room = result.scalar_one_or_none()
    if not room:
        raise ValueError("Raum nicht gefunden")
    return room


def _validate_role(role: str):
    valid = {"SOC", "APT", "GM", "CYREM", "SPECTATOR"}
    if _settings.DEV_MODE:
        valid.update({"LLM", "SOC_LLM", "APT_LLM"})
    if role not in valid:
        raise ValueError(f"Ungültige Rolle: {role}")


def _check_role_limits(existing_players: list[Player], new_role: str):
    role_counts = {}
    for p in existing_players:
        role_counts[p.role] = role_counts.get(p.role, 0) + 1

    # Define limits mapping
    limits = {
        "APT": (_settings.MAX_APT_PLAYERS, "Es gibt bereits einen APT-Spieler"),
        "GM": (_settings.MAX_GM_PLAYERS, "Es gibt bereits einen GameMaster"),
        "CYREM": (_settings.MAX_CYREM_PLAYERS, "Es gibt bereits einen CYREM-Koordinator"),
        "SOC": (_settings.MAX_SOC_PLAYERS, f"Maximal {_settings.MAX_SOC_PLAYERS} SOC-Spieler"),
        "SPECTATOR": (_settings.MAX_SPECTATOR_PLAYERS, f"Maximal {_settings.MAX_SPECTATOR_PLAYERS} Zuschauer"),
        "LLM": (_settings.MAX_LLM_PLAYERS, "Es gibt bereits einen LLM-Spieler"),
        "SOC_LLM": (_settings.MAX_SOC_LLM_PLAYERS, "Es gibt bereits einen SOC_LLM-Spieler"),
        "APT_LLM": (_settings.MAX_APT_LLM_PLAYERS, "Es gibt bereits einen APT_LLM-Spieler"),
    }

    if new_role in limits:
        limit, message = limits[new_role]
        if role_counts.get(new_role, 0) >= limit:
            raise ValueError(message)
