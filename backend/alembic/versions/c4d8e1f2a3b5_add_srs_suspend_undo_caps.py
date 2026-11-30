"""add srs suspend undo and caps

Revision ID: c4d8e1f2a3b5
Revises: 2f9c1a7e4b6d
Create Date: 2026-11-30 13:55:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c4d8e1f2a3b5"
down_revision: str | None = "2f9c1a7e4b6d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("srs_cards") as batch_op:
        batch_op.add_column(sa.Column("suspended", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True))

    with op.batch_alter_table("srs_review_logs") as batch_op:
        batch_op.add_column(sa.Column("undone", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column("previous_state", sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column("new_state", sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column("previous_due_date", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("previous_repetitions", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("previous_lapses", sa.Integer(), nullable=True))
        batch_op.alter_column("previous_interval_days", existing_type=sa.Integer(), nullable=True)
        batch_op.alter_column("previous_ease_factor", existing_type=sa.Float(), nullable=True)

    with op.batch_alter_table("srs_cards") as batch_op:
        batch_op.alter_column("suspended", server_default=None)
    with op.batch_alter_table("srs_review_logs") as batch_op:
        batch_op.alter_column("undone", server_default=None)


def downgrade() -> None:
    with op.batch_alter_table("srs_review_logs") as batch_op:
        batch_op.alter_column(
            "previous_ease_factor",
            existing_type=sa.Float(),
            nullable=False,
            server_default="2.5",
        )
        batch_op.alter_column(
            "previous_interval_days",
            existing_type=sa.Integer(),
            nullable=False,
            server_default="0",
        )
        batch_op.drop_column("previous_lapses")
        batch_op.drop_column("previous_repetitions")
        batch_op.drop_column("previous_due_date")
        batch_op.drop_column("new_state")
        batch_op.drop_column("previous_state")
        batch_op.drop_column("undone")

    with op.batch_alter_table("srs_cards") as batch_op:
        batch_op.drop_column("suspended_at")
        batch_op.drop_column("suspended")
