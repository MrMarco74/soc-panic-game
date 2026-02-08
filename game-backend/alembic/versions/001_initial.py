"""Initial schema

Revision ID: 001
Revises:
Create Date: 2025-01-01 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "cards",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("category", sa.String(), nullable=False, index=True),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("icon", sa.String(), nullable=True),
        sa.Column("cost", sa.Integer(), nullable=True),
        sa.Column("text", postgresql.JSON(), nullable=False, server_default="[]"),
        sa.Column("footer", sa.String(), nullable=True),
        sa.Column("card_type", sa.String(), nullable=True),
        sa.Column("is_free_card", sa.Boolean(), default=False),
        sa.Column("tool_class", sa.String(), nullable=True),
        sa.Column("requires_target_stage", sa.Integer(), nullable=True),
        sa.Column("synergy_with", postgresql.JSON(), nullable=True),
        sa.Column("dice_effect", postgresql.JSON(), nullable=True),
        sa.Column("effect_type", sa.String(), nullable=True),
        sa.Column("effect_value", sa.String(), nullable=True),
        sa.Column("counter_type", sa.String(), nullable=True),
        sa.Column("play_phase", sa.String(), nullable=True),
        sa.Column("rarity", sa.String(), nullable=True),
        sa.Column("slug", sa.String(), nullable=True),
        sa.Column("requires_target", sa.Boolean(), default=False),
    )

    op.create_table(
        "cyrem_scenarios",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("icon", sa.String(), nullable=True),
        sa.Column("card_type", sa.String(), nullable=True),
        sa.Column("category", sa.String(), nullable=True),
        sa.Column("scenario", postgresql.JSON(), nullable=False, server_default="[]"),
        sa.Column("learning_goals", postgresql.JSON(), nullable=False, server_default="[]"),
        sa.Column("team_actions", postgresql.JSON(), nullable=False, server_default="[]"),
        sa.Column("moderator_actions", postgresql.JSON(), nullable=False, server_default="[]"),
        sa.Column("injects", postgresql.JSON(), nullable=False, server_default="[]"),
        sa.Column("evaluation", postgresql.JSON(), nullable=False, server_default="[]"),
    )

    op.create_table(
        "rooms",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("room_code", sa.String(6), unique=True, nullable=False, index=True),
        sa.Column("status", sa.String(), nullable=False, server_default="LOBBY"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("host_player_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("active_scenario_id", sa.String(), sa.ForeignKey("cyrem_scenarios.id"), nullable=True),
        sa.Column("cyrem_notes", sa.Text(), nullable=True),
        sa.Column("eval_checklist", postgresql.JSON(), nullable=True),
        sa.Column("paused", sa.Boolean(), server_default="false"),
    )

    op.create_table(
        "players",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("room_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("rooms.id"), nullable=False),
        sa.Column("name", sa.String(20), nullable=False),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("token", sa.String(), nullable=False, unique=True),
        sa.Column("connected", sa.Boolean(), server_default="false"),
        sa.Column("last_seen", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "game_states",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("room_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("rooms.id"), unique=True, nullable=False),
        sa.Column("round_number", sa.Integer(), server_default="1"),
        sa.Column("phase", sa.String(), nullable=False, server_default="SETUP"),
        sa.Column("max_rounds", sa.Integer(), server_default="8"),
        sa.Column("cost_multiplier", sa.Float(), server_default="1.0"),
        sa.Column("synergy_chain", postgresql.JSON(), server_default="[]"),
        sa.Column("winner", sa.String(), nullable=True),
        sa.Column("win_reason", sa.String(), nullable=True),
        sa.Column("apt_target_card_id", sa.String(), sa.ForeignKey("cards.id"), nullable=True),
        sa.Column("apt_target_stage", sa.Integer(), server_default="0"),
        sa.Column("apt_target_choices", postgresql.JSON(), nullable=True),
        sa.Column("stats", postgresql.JSON(), server_default="{}"),
        sa.Column("current_turn", sa.String(), nullable=True),
    )

    op.create_table(
        "player_game_states",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("game_state_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("game_states.id"), nullable=False),
        sa.Column("player_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("players.id"), nullable=False),
        sa.Column("points", sa.Integer(), server_default="0"),
        sa.Column("hand", postgresql.JSON(), server_default="[]"),
        sa.Column("played_cards", postgresql.JSON(), server_default="[]"),
        sa.Column("active_effects", postgresql.JSON(), server_default="[]"),
        sa.Column("insider_card_id", sa.String(), sa.ForeignKey("cards.id"), nullable=True),
        sa.Column("insider_triggered", sa.Boolean(), server_default="false"),
        sa.Column("switched_to_apt", sa.Boolean(), server_default="false"),
        sa.UniqueConstraint("game_state_id", "player_id", name="uq_game_player"),
    )

    op.create_table(
        "decks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("game_state_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("game_states.id"), nullable=False),
        sa.Column("category", sa.String(), nullable=False),
        sa.Column("card_ids", postgresql.JSON(), server_default="[]"),
        sa.UniqueConstraint("game_state_id", "category", name="uq_game_deck_category"),
    )

    op.create_table(
        "game_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("game_state_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("game_states.id"), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("entry_type", sa.String(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("visible_to", postgresql.JSON(), server_default="[]"),
    )

    op.create_table(
        "pending_actions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("game_state_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("game_states.id"), nullable=False),
        sa.Column("action_type", sa.String(), nullable=False),
        sa.Column("data", postgresql.JSON(), server_default="{}"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved", sa.Boolean(), server_default="false"),
    )


def downgrade():
    op.drop_table("pending_actions")
    op.drop_table("game_logs")
    op.drop_table("decks")
    op.drop_table("player_game_states")
    op.drop_table("game_states")
    op.drop_table("players")
    op.drop_table("rooms")
    op.drop_table("cyrem_scenarios")
    op.drop_table("cards")
