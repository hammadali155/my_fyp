from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.models.badge import UserBadge
from app.models.quran import Word
from app.models.user import User
from app.models.xp_event import XPEvent
from app.services.progress_service import ProgressService


def utc_week_start(now: datetime) -> datetime:
    return (now - timedelta(days=now.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0
    )


@pytest.mark.asyncio
async def test_summary_uses_ledger_for_weekly_xp_and_user_for_total(
    client: AsyncClient, auth_headers, db_session
):
    user = (await db_session.execute(select(User))).scalars().one()
    user.xp = 999
    week_start = utc_week_start(datetime.now(UTC))
    db_session.add_all(
        [
            XPEvent(
                user_id=user.id,
                amount=10,
                reason="review",
                created_at=week_start + timedelta(hours=1),
            ),
            XPEvent(
                user_id=user.id,
                amount=30,
                reason="quiz",
                created_at=week_start + timedelta(days=2),
            ),
            XPEvent(
                user_id=user.id,
                amount=100,
                reason="review",
                created_at=week_start - timedelta(days=1),
            ),
        ]
    )
    await db_session.commit()

    response = await client.get("/api/v1/progress/summary", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["xp_total"] == 999
    assert body["xp_weekly"] == 40
    assert body["active_days"] == 2
    assert len(body["weekly_xp"]) == 7
    assert sum(day["xp"] for day in body["weekly_xp"]) == 40
    assert body["weekly_xp"][0]["label"] == "M"


@pytest.mark.asyncio
async def test_summary_badges_are_earned_once_and_idempotent(
    client: AsyncClient, auth_headers, seed_quran_data, db_session
):
    word_id = (await db_session.execute(select(Word.id).limit(1))).scalar_one()
    created = await client.post(
        "/api/v1/srs/cards",
        json={"item_type": "vocabulary", "front": "f", "back": "b", "word_id": word_id},
        headers=auth_headers,
    )
    assert created.status_code == 201
    card_id = created.json()["id"]
    response = await client.post(
        "/api/v1/srs/review",
        json={"card_id": card_id, "rating": 4, "review_duration_ms": 1000},
        headers=auth_headers,
    )
    assert response.status_code == 200

    user = (await db_session.execute(select(User))).scalars().one()
    service = ProgressService(db_session)
    assert await service.check_and_award_badges(user.id) == []
    assert await service.check_and_award_badges(user.id) == []

    earned = (
        await db_session.execute(
            select(func.count())
            .select_from(UserBadge)
            .where(UserBadge.user_id == user.id)
        )
    ).scalar_one()
    assert earned == 1

    summary = await client.get("/api/v1/progress/summary", headers=auth_headers)
    assert summary.json()["badges_earned"] == 1
    events = (
        await db_session.execute(
            select(XPEvent).where(XPEvent.user_id == user.id)
        )
    ).scalars().all()
    assert len(events) == 1
    assert events[0].amount == 15
    assert events[0].reason == "review"


@pytest.mark.asyncio
async def test_summary_streak_uses_single_transition_source(
    client: AsyncClient, auth_headers, db_session
):
    user = (await db_session.execute(select(User))).scalars().one()
    today = datetime.now(UTC).date()
    user.streak_days = 9
    user.last_activity_date = today - timedelta(days=3)
    user.last_review_date = today - timedelta(days=3)
    await db_session.commit()

    await ProgressService(db_session).apply_activity(user.id, today)
    await db_session.commit()

    summary = await client.get("/api/v1/progress/summary", headers=auth_headers)
    assert summary.status_code == 200
    assert summary.json()["streak_days"] == 1
    assert user.streak_days == 1


@pytest.mark.asyncio
async def test_weekly_xp_buckets_are_keyed_by_utc_date(client: AsyncClient, auth_headers, db_session):
    user = (await db_session.execute(select(User))).scalars().one()
    week_start = utc_week_start(datetime.now(UTC))
    db_session.add(
        XPEvent(
            user_id=user.id,
            amount=7,
            reason="challenge",
            created_at=week_start + timedelta(days=6, hours=23),
        )
    )
    await db_session.commit()
    body = (await client.get("/api/v1/progress/summary", headers=auth_headers)).json()
    assert body["weekly_xp"][6]["xp"] == 7
    assert body["weekly_xp"][6]["date"] == (week_start + timedelta(days=6)).date().isoformat()
