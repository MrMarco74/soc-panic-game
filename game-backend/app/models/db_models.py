import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class Card(Base):
    __tablename__ = "cards"

    id = Column(String, primary_key=True)
    category = Column(String, nullable=False, index=True)
    title = Column(String, nullable=False)
    icon = Column(String, nullable=True)
    cost = Column(Integer, nullable=True)
    text = Column(JSON, nullable=False, default=list)
    footer = Column(String, nullable=True)
    card_type = Column(String, nullable=True)
    is_free_card = Column(Boolean, default=False)
    tool_class = Column(String, nullable=True)
    requires_target_stage = Column(Integer, nullable=True)
    synergy_with = Column(JSON, nullable=True)
    dice_effect = Column(JSON, nullable=True)
    effect_type = Column(String, nullable=True)
    effect_value = Column(String, nullable=True)
    counter_type = Column(String, nullable=True)
    play_phase = Column(String, nullable=True)
    rarity = Column(String, nullable=True)
    slug = Column(String, nullable=True)
    requires_target = Column(Boolean, default=False)
    effects = Column(JSON, nullable=True, default=list)


class CyremScenario(Base):
    __tablename__ = "cyrem_scenarios"

    id = Column(String, primary_key=True)
    title = Column(String, nullable=False)
    icon = Column(String, nullable=True)
    card_type = Column(String, nullable=True)
    category = Column(String, nullable=True)
    scenario = Column(JSON, nullable=False, default=list)
    learning_goals = Column(JSON, nullable=False, default=list)
    team_actions = Column(JSON, nullable=False, default=list)
    moderator_actions = Column(JSON, nullable=False, default=list)
    injects = Column(JSON, nullable=False, default=list)
    evaluation = Column(JSON, nullable=False, default=list)


class Room(Base):
    __tablename__ = "rooms"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    room_code = Column(String(6), unique=True, nullable=False, index=True)
    status = Column(String, nullable=False, default="LOBBY")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    host_player_id = Column(UUID(as_uuid=True), nullable=True)
    active_scenario_id = Column(String, ForeignKey("cyrem_scenarios.id"), nullable=True)
    cyrem_notes = Column(Text, nullable=True)
    eval_checklist = Column(JSON, nullable=True, default=dict)
    paused = Column(Boolean, default=False)
    ai_difficulty = Column(String, nullable=True)

    players = relationship("Player", back_populates="room", cascade="all, delete-orphan")
    game_state = relationship("GameState", back_populates="room", uselist=False, cascade="all, delete-orphan")


class Player(Base):
    __tablename__ = "players"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    room_id = Column(UUID(as_uuid=True), ForeignKey("rooms.id"), nullable=False)
    name = Column(String(20), nullable=False)
    role = Column(String, nullable=False)
    token = Column(String, nullable=False, unique=True)
    connected = Column(Boolean, default=False)
    ready = Column(Boolean, default=False)
    is_bot = Column(Boolean, default=False)
    bot_difficulty = Column(String, nullable=True)
    last_seen = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    room = relationship("Room", back_populates="players")
    game_state_data = relationship("PlayerGameState", back_populates="player", uselist=False)


class GameState(Base):
    __tablename__ = "game_states"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    room_id = Column(UUID(as_uuid=True), ForeignKey("rooms.id"), unique=True, nullable=False)
    round_number = Column(Integer, default=1)
    phase = Column(String, nullable=False, default="SETUP")
    max_rounds = Column(Integer, default=8)
    cost_multiplier = Column(Float, default=1.0)
    synergy_chain = Column(JSON, default=list)
    winner = Column(String, nullable=True)
    win_reason = Column(String, nullable=True)
    apt_target_card_id = Column(String, ForeignKey("cards.id"), nullable=True)
    apt_target_stage = Column(Integer, default=0)
    apt_target_choices = Column(JSON, nullable=True)
    stats = Column(JSON, default=dict)
    current_turn = Column(String, nullable=True)

    room = relationship("Room", back_populates="game_state")
    player_states = relationship("PlayerGameState", back_populates="game_state", cascade="all, delete-orphan")
    decks = relationship("Deck", back_populates="game_state", cascade="all, delete-orphan")
    log_entries = relationship("GameLog", back_populates="game_state", cascade="all, delete-orphan")
    pending_actions = relationship("PendingAction", back_populates="game_state", cascade="all, delete-orphan")


class PlayerGameState(Base):
    __tablename__ = "player_game_states"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    game_state_id = Column(UUID(as_uuid=True), ForeignKey("game_states.id"), nullable=False)
    player_id = Column(UUID(as_uuid=True), ForeignKey("players.id"), nullable=False)
    points = Column(Integer, default=0)
    hand = Column(JSON, default=list)
    played_cards = Column(JSON, default=list)
    active_effects = Column(JSON, default=list)
    insider_card_id = Column(String, ForeignKey("cards.id"), nullable=True)
    insider_triggered = Column(Boolean, default=False)
    switched_to_apt = Column(Boolean, default=False)
    phase_ready = Column(Boolean, default=False)

    game_state = relationship("GameState", back_populates="player_states")
    player = relationship("Player", back_populates="game_state_data")

    __table_args__ = (
        UniqueConstraint("game_state_id", "player_id", name="uq_game_player"),
    )


class Deck(Base):
    __tablename__ = "decks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    game_state_id = Column(UUID(as_uuid=True), ForeignKey("game_states.id"), nullable=False)
    category = Column(String, nullable=False)
    card_ids = Column(JSON, default=list)

    game_state = relationship("GameState", back_populates="decks")

    __table_args__ = (
        UniqueConstraint("game_state_id", "category", name="uq_game_deck_category"),
    )


class GameLog(Base):
    __tablename__ = "game_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    game_state_id = Column(UUID(as_uuid=True), ForeignKey("game_states.id"), nullable=False)
    timestamp = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    entry_type = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    visible_to = Column(JSON, default=list)

    game_state = relationship("GameState", back_populates="log_entries")


class PendingAction(Base):
    __tablename__ = "pending_actions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    game_state_id = Column(UUID(as_uuid=True), ForeignKey("game_states.id"), nullable=False)
    action_type = Column(String, nullable=False)
    data = Column(JSON, default=dict)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    resolved = Column(Boolean, default=False)

    game_state = relationship("GameState", back_populates="pending_actions")
