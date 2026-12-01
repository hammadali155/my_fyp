"""add srs integrity checks

Revision ID: af458d94019b
Revises: b7224c79c2f2
Create Date: 2026-11-24 00:45:33.918672

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "af458d94019b"
down_revision: str | None = "b7224c79c2f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _is_sqlite() -> bool:
    return op.get_context().dialect.name == "sqlite"


def upgrade() -> None:
    if _is_sqlite():
        with op.batch_alter_table(
            "srs_cards",
            recreate="always",
            table_args=(
                sa.CheckConstraint(
                    "state IN ('new', 'learning', 'review', 'graduated')",
                    name="ck_srs_cards_state",
                ),
            ),
        ):
            pass

        with op.batch_alter_table(
            "srs_review_logs",
            recreate="always",
            table_args=(
                sa.CheckConstraint("rating BETWEEN 1 AND 4", name="ck_srs_review_logs_rating"),
            ),
        ):
            pass
        return

    op.create_check_constraint(
        "ck_srs_cards_state",
        "srs_cards",
        "state IN ('new', 'learning', 'review', 'graduated')",
    )
    op.create_check_constraint(
        "ck_srs_review_logs_rating",
        "srs_review_logs",
        "rating BETWEEN 1 AND 4",
    )


def downgrade() -> None:
    if _is_sqlite():
        with op.batch_alter_table("srs_review_logs", recreate="always") as batch_op:
            batch_op.drop_constraint("ck_srs_review_logs_rating", type_="check")

        with op.batch_alter_table("srs_cards", recreate="always") as batch_op:
            batch_op.drop_constraint("ck_srs_cards_state", type_="check")
        return

    op.drop_constraint("ck_srs_review_logs_rating", "srs_review_logs", type_="check")
    op.drop_constraint("ck_srs_cards_state", "srs_cards", type_="check")
