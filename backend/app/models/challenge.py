from __future__ import annotations

from datetime import date

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class DailyChallengeCompletion(TimestampMixin, Base):
    __tablename__ = "daily_challenge_completions"
    __table_args__ = (
        UniqueConstraint("user_id", "challenge_date", name="uq_daily_challenge_user_date"),
        Index("ix_daily_challenge_user_date", "user_id", "challenge_date"),
        CheckConstraint("score >= 0", name="ck_daily_challenge_score"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    challenge_date: Mapped[date] = mapped_column(Date, nullable=False)
    challenge_key: Mapped[str] = mapped_column(String(64), nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False)

    def __repr__(self) -> str:
        return f"<DailyChallengeCompletion user_id={self.user_id} date={self.challenge_date}>"
