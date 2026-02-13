"""Add effects JSON column to cards table

Revision ID: 002
Revises: 001
Create Date: 2026-02-13 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("cards", sa.Column("effects", postgresql.JSON(), nullable=True, server_default="[]"))


def downgrade():
    op.drop_column("cards", "effects")
