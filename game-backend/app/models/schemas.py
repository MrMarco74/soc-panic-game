from __future__ import annotations

import uuid
from typing import Any, Optional

from pydantic import BaseModel, Field


class RoomCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=20)
    role: str
    ai_difficulty: Optional[str] = None


class RoomJoin(BaseModel):
    name: str = Field(..., min_length=1, max_length=20)
    role: str


class BotAdd(BaseModel):
    role: str
    difficulty: str = "standard"


class PlayerResponse(BaseModel):
    id: str
    name: str
    role: str
    connected: bool
    is_bot: bool = False


class RoomResponse(BaseModel):
    room_code: str
    status: str
    players: list[PlayerResponse]
    host_player_id: Optional[str] = None
    game_state: Optional[dict] = None


class RoomCreatedResponse(BaseModel):
    room_code: str
    player_id: str
    token: str


class RoomJoinedResponse(BaseModel):
    player_id: str
    token: str


class CardResponse(BaseModel):
    id: str
    category: str
    title: str
    icon: Optional[str] = None
    cost: Optional[int] = None
    text: list[str]
    footer: Optional[str] = None
    card_type: Optional[str] = None
    is_free_card: bool = False
    tool_class: Optional[str] = None
    requires_target_stage: Optional[int] = None
    synergy_with: Optional[list[str]] = None
    dice_effect: Optional[dict] = None
    slug: Optional[str] = None


class CardListResponse(BaseModel):
    cards: list[CardResponse]
    total: int


class CyremScenarioResponse(BaseModel):
    id: str
    title: str
    icon: Optional[str] = None
    scenario: list[str]
    learning_goals: list[str]
    team_actions: list[str]
    moderator_actions: list[str]
    injects: list[str]
    evaluation: list[str]


class WSMessage(BaseModel):
    type: str
    data: dict = Field(default_factory=dict)


class GameStateView(BaseModel):
    room_code: str
    status: str
    round_number: int
    phase: str
    max_rounds: int
    cost_multiplier: float = 1.0
    winner: Optional[str] = None
    win_reason: Optional[str] = None
    paused: bool = False

    my_player: PlayerStateView
    players: list[PlayerSummary]

    apt_target: Optional[TargetView] = None
    synergy_chain: list[str] = []
    decks: dict[str, int] = {}
    log: list[LogEntry] = []
    pending_actions: list[dict] = []

    active_scenario: Optional[CyremScenarioResponse] = None
    cyrem_notes: Optional[str] = None
    eval_checklist: Optional[dict] = None


class PlayerStateView(BaseModel):
    id: str
    name: str
    role: str
    points: int
    hand: list[dict]
    played_cards: list[dict] = []
    active_effects: list[dict] = []
    insider_triggered: bool = False
    switched_to_apt: bool = False


class PlayerSummary(BaseModel):
    id: str
    name: str
    role: str
    points: int
    hand_count: int
    connected: bool


class TargetView(BaseModel):
    card_id: Optional[str] = None
    title: Optional[str] = None
    current_stage: int = 0
    stages: list[StageView] = []
    points_per_stage: Optional[str] = None
    choices: Optional[list[dict]] = None


class StageView(BaseModel):
    index: int
    name: str
    optional: bool = False
    done: bool = False
    current: bool = False


class LogEntry(BaseModel):
    timestamp: str
    entry_type: str
    message: str


class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None
