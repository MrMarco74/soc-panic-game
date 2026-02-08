from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class PlayerSnapshot(BaseModel):
    """Player state snapshot (full hand visible — training data)."""

    player_id: str
    name: str
    role: str
    points: int
    hand: list[dict]
    played_cards: list[dict]
    active_effects: list[dict]
    insider_triggered: bool
    switched_to_apt: bool


class GameSnapshot(BaseModel):
    """Complete game state at a point in time."""

    round_number: int
    phase: str
    cost_multiplier: float
    synergy_chain: list[str]
    apt_target_stage: int
    apt_target_card_id: str | None
    players: list[PlayerSnapshot]
    decks: dict[str, int]


class RecordMetadata(BaseModel):
    room_code: str
    all_player_ids: list[str]
    recording_version: str = "1.0"


class ActionRecord(BaseModel):
    """Single recorded action/turn."""

    game_id: str
    turn_number: int
    timestamp: datetime
    player_id: str
    player_role: str
    action_type: str
    action_data: dict
    state_before: GameSnapshot
    state_after: GameSnapshot
    result: dict
    metadata: RecordMetadata
