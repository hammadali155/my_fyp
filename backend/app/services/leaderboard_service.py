from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.user import User
from app.models.xp_event import XPEvent
from app.schemas.progress import LeaderboardEntry, LeaderboardResponse
from app.services.progress_service import utc_week_start

logger = get_logger("services.leaderboard")

LeaderboardPeriod = Literal["weekly", "all"]


class LeaderboardService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _ranked_rows(self, period: LeaderboardPeriod, start: datetime) -> list[tuple[int, str, int]]:
        if period == "weekly":
            result = await self.db.execute(
                select(User.id, User.name, func.sum(XPEvent.amount).label("xp"))
                .join(XPEvent, XPEvent.user_id == User.id)
                .where(User.is_active.is_(True), XPEvent.created_at >= start)
                .group_by(User.id, User.name)
                .order_by(func.sum(XPEvent.amount).desc(), User.id.asc())
            )
        elif period == "all":
            result = await self.db.execute(
                select(User.id, User.name, User.xp)
                .where(User.is_active.is_(True), User.xp > 0)
                .order_by(User.xp.desc(), User.id.asc())
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="period must be 'weekly' or 'all'",
            )
        return [(row[0], row[1], int(row[2])) for row in result.all()]

    async def get_leaderboard(
        self,
        *,
        period: LeaderboardPeriod,
        user_id: int,
        limit: int = 20,
        now: datetime | None = None,
    ) -> LeaderboardResponse:
        start = utc_week_start(now)
        rows = await self._ranked_rows(period, start)
        entries = [
            LeaderboardEntry(
                rank=index,
                user_id=row[0],
                name=row[1],
                xp=row[2],
                is_current_user=row[0] == user_id,
            )
            for index, row in enumerate(rows[:limit], start=1)
        ]
        current = next((entry for entry in entries if entry.is_current_user), None)
        if current is None:
            position = next(
                (index for index, row in enumerate(rows, start=1) if row[0] == user_id),
                None,
            )
            if position is not None:
                row = rows[position - 1]
                current = LeaderboardEntry(
                    rank=position,
                    user_id=row[0],
                    name=row[1],
                    xp=row[2],
                    is_current_user=True,
                )
        week_start: date | None = start.date() if period == "weekly" else None
        return LeaderboardResponse(
            period=period,
            week_start=week_start,
            entries=entries,
            current_user=current,
        )
