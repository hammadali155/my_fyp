from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Query

from app.core.deps import CurrentUser, DbSession
from app.core.logging import get_logger
from app.schemas.progress import (
    BadgeItem,
    BadgeListResponse,
    LeaderboardResponse,
    ProgressSummaryResponse,
)
from app.services.leaderboard_service import LeaderboardService
from app.services.progress_service import ProgressService

router = APIRouter(prefix="/progress", tags=["Progress"])
logger = get_logger("api.progress")


@router.get(
    "/summary",
    response_model=ProgressSummaryResponse,
    summary="Show the current user's real XP, streak and badge summary",
)
async def progress_summary(db: DbSession, current_user: CurrentUser) -> ProgressSummaryResponse:
    return await ProgressService(db).get_summary(user_id=current_user.id)


@router.get(
    "/leaderboard",
    response_model=LeaderboardResponse,
    summary="Rank active learners by weekly or all-time XP",
)
async def leaderboard(
    db: DbSession,
    current_user: CurrentUser,
    period: Literal["weekly", "all"] = "weekly",
    limit: int = Query(20, ge=1, le=100),
) -> LeaderboardResponse:
    return await LeaderboardService(db).get_leaderboard(
        period=period, user_id=current_user.id, limit=limit
    )


@router.get(
    "/badges",
    response_model=BadgeListResponse,
    summary="List the current user's badge catalog with earned status",
)
async def list_badges(db: DbSession, current_user: CurrentUser) -> BadgeListResponse:
    service = ProgressService(db)
    badges = await service.get_badges(user_id=current_user.id)
    items = [BadgeItem(**b) for b in badges]
    earned = sum(1 for b in items if b.earned)
    return BadgeListResponse(items=items, total=len(items), earned_count=earned)
