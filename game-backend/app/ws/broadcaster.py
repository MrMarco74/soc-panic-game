import json
import logging
import uuid
from typing import Optional

from fastapi import WebSocket
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy import select

from app.models.db_models import Player, Room
from app.ws.state_sync import create_player_view

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections per room."""

    def __init__(self):
        # {room_code: {player_id: WebSocket}}
        self._connections: dict[str, dict[str, WebSocket]] = {}
        # {room_code: {player_id: "GLOBAL"|"SOC"|"APT"}}
        self._spectator_follow: dict[str, dict[str, str]] = {}

    def connect(self, room_code: str, player_id: str, ws: WebSocket):
        if room_code not in self._connections:
            self._connections[room_code] = {}
        self._connections[room_code][player_id] = ws

    def disconnect(self, room_code: str, player_id: str):
        if room_code in self._connections:
            self._connections[room_code].pop(player_id, None)
            if not self._connections[room_code]:
                del self._connections[room_code]
        # Clean up spectator follow state
        if room_code in self._spectator_follow:
            self._spectator_follow[room_code].pop(player_id, None)
            if not self._spectator_follow[room_code]:
                del self._spectator_follow[room_code]

    def get_connections(self, room_code: str) -> dict[str, WebSocket]:
        return self._connections.get(room_code, {})

    def set_spectator_follow(self, room_code: str, player_id: str, side: str):
        """Set the follow-side preference for a spectator."""
        if room_code not in self._spectator_follow:
            self._spectator_follow[room_code] = {}
        self._spectator_follow[room_code][player_id] = side

    def get_spectator_follow(self, room_code: str, player_id: str) -> str:
        """Get the follow-side preference for a spectator (default GLOBAL)."""
        return self._spectator_follow.get(room_code, {}).get(player_id, "GLOBAL")

    async def broadcast_state(self, db: AsyncSession, room_code: str):
        """Send filtered state to each connected player in the room."""
        connections = self.get_connections(room_code)
        if not connections:
            return

        result = await db.execute(
            select(Room)
            .where(Room.room_code == room_code)
            .options(
                selectinload(Room.players),
                selectinload(Room.game_state),
            )
        )
        room = result.scalar_one_or_none()
        if not room:
            return

        for player_id_str, ws in list(connections.items()):
            try:
                player_id = uuid.UUID(player_id_str)
                player = next((p for p in room.players if p.id == player_id), None)
                if not player:
                    continue

                follow_side = None
                if player.role == "SPECTATOR":
                    follow_side = self.get_spectator_follow(room_code, player_id_str)

                view = await create_player_view(db, room, player, follow_side=follow_side)
                await ws.send_json({"type": "state_update", "data": view})
            except Exception as e:
                logger.exception("Error broadcasting state to player %s: %s", player_id_str, e)
                self.disconnect(room_code, player_id_str)

    async def broadcast_state_to_player(self, db: AsyncSession, room_code: str, player_id_str: str):
        """Send filtered state to a single player (e.g. after spectator perspective switch)."""
        connections = self.get_connections(room_code)
        ws = connections.get(player_id_str)
        if not ws:
            return

        result = await db.execute(
            select(Room)
            .where(Room.room_code == room_code)
            .options(
                selectinload(Room.players),
                selectinload(Room.game_state),
            )
        )
        room = result.scalar_one_or_none()
        if not room:
            return

        player_id = uuid.UUID(player_id_str)
        player = next((p for p in room.players if p.id == player_id), None)
        if not player:
            return

        follow_side = None
        if player.role == "SPECTATOR":
            follow_side = self.get_spectator_follow(room_code, player_id_str)

        try:
            view = await create_player_view(db, room, player, follow_side=follow_side)
            await ws.send_json({"type": "state_update", "data": view})
        except Exception as e:
            logger.exception("Error sending state to player %s: %s", player_id_str, e)
            self.disconnect(room_code, player_id_str)

    async def broadcast_event(self, room_code: str, event_type: str, data: dict):
        """Broadcast an event to all players in a room."""
        connections = self.get_connections(room_code)
        for player_id_str, ws in list(connections.items()):
            try:
                await ws.send_json({"type": event_type, "data": data})
            except Exception:
                self.disconnect(room_code, player_id_str)

    async def send_to_player(self, room_code: str, player_id: str, message: dict):
        """Send a message to a specific player."""
        connections = self.get_connections(room_code)
        ws = connections.get(player_id)
        if ws:
            try:
                await ws.send_json(message)
            except Exception:
                self.disconnect(room_code, player_id)

    async def send_personal_event(self, player_id: uuid.UUID, event_type: str, data: dict):
        """Send a specific event to a player by their ID, searching across all rooms."""
        player_id_str = str(player_id)
        for room_code, players in self._connections.items():
            if player_id_str in players:
                ws = players[player_id_str]
                try:
                    await ws.send_json({"type": event_type, "data": data})
                except Exception:
                    self.disconnect(room_code, player_id_str)
                return


manager = ConnectionManager()
