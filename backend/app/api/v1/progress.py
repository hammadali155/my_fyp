from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query, Request

from app.core.cache import CacheClient, cached_json, get_cache, make_request_cache_key
from app.core.deps import CurrentUser, DbSession
from app.core.logging import get_logger
from app.schemas.progress import (
    BadgeItem,
    BadgeListResponse,
    DailyChallengeCompleteRequest,
    DailyChallengeCompleteResponse,
    DailyChallengeResponse,
    LeaderboardResponse,
    ProgressSummaryResponse,
)
from app.services.challenge_service import ChallengeService
from app.services.leaderboard_service import LeaderboardService
from app.services.progress_service import ProgressService

router = APIRouter(prefix="/progress", tags=["Progress"])
challenge_router = APIRouter(prefix="/challenges", tags=["Daily Challenge"])
logger = get_logger("api.progress")


@router.get(
    "/summary",
    response_model=ProgressSummaryResponse,
    summary="Show the current user's real XP, streak and badge summary",
)
async def progress_summary(
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
    cache: CacheClient = Depends(get_cache),
) -> ProgressSummaryResponse:
    async def build() -> ProgressSummaryResponse:
        return await ProgressService(db).get_summary(user_id=current_user.id)

    return await cached_json(
        cache,
        make_request_cache_key(f"progress:summary:{current_user.id}", request),
        build,
    )


@router.get(
    "/leaderboard",
    response_model=LeaderboardResponse,
    summary="Rank active learners by weekly or all-time XP",
)
async def leaderboard(
    request: Request,
    db: DbSession,
    current_user: CurrentUser,
    period: Literal["weekly", "all"] = "weekly",
    limit: int = Query(20, ge=1, le=100),
    cache: CacheClient = Depends(get_cache),
) -> LeaderboardResponse:
    async def build() -> LeaderboardResponse:
        return await LeaderboardService(db).get_leaderboard(
            period=period, user_id=current_user.id, limit=limit
        )

    return await cached_json(
        cache,
        make_request_cache_key(f"progress:leaderboard:{current_user.id}", request),
        build,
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


@challenge_router.get(
    "/daily",
    response_model=DailyChallengeResponse,
    summary="Get today's deterministic corpus-derived daily challenge",
)
async def daily_challenge(db: DbSession, current_user: CurrentUser) -> DailyChallengeResponse:
    return await ChallengeService(db).build_challenge(user_id=current_user.id)


@challenge_router.post(
    "/daily/complete",
    response_model=DailyChallengeCompleteResponse,
    summary="Submit today's daily challenge answer (idempotent per day)",
)
async def complete_daily_challenge(
    payload: DailyChallengeCompleteRequest,
    db: DbSession,
    current_user: CurrentUser,
) -> DailyChallengeCompleteResponse:
    return await ChallengeService(db).complete(
        user_id=current_user.id,
        key=payload.challenge_key,
        option_id=payload.option_id,
    )
