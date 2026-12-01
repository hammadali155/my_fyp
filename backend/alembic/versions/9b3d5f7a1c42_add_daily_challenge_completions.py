"""add daily challenge completions

Revision ID: 9b3d5f7a1c42
Revises: 2f9c1a7e4b6d
Create Date: 2026-11-30 19:10:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "9b3d5f7a1c42"
down_revision: str | None = "c3f7a1d9b5e2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "daily_challenge_completions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("challenge_date", sa.Date(), nullable=False),
        sa.Column("challenge_key", sa.String(length=64), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "challenge_date", name="uq_daily_challenge_user_date"),
        sa.CheckConstraint("score >= 0", name="ck_daily_challenge_score"),
    )
    op.create_index(
        "ix_daily_challenge_user_date",
        "daily_challenge_completions",
        ["user_id", "challenge_date"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_daily_challenge_user_date", table_name="daily_challenge_completions"
    )
    op.drop_table("daily_challenge_completions")
