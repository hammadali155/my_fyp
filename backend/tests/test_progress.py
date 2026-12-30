from __future__ import annotations

from datetime import date, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.models.deck import Deck
from app.models.user import User
from app.services.progress_service import (
    ProgressService,
    compute_streak_update,
    xp_for_rating,
)


def test_streak_same_day_unchanged():
    today = date(2026, 10, 4)
    assert compute_streak_update(today, 5, today) == 5


def test_streak_consecutive_day_increments():
    today = date(2026, 10, 4)
    assert compute_streak_update(today - timedelta(days=1), 5, today) == 6


def test_streak_missed_day_resets():
    today = date(2026, 10, 4)
    assert compute_streak_update(today - timedelta(days=2), 5, today) == 1
    assert compute_streak_update(None, 0, today) == 1


def test_xp_table():
    assert xp_for_rating(1) == 2
    assert xp_for_rating(4) == 15


@pytest.mark.asyncio
async def test_apply_activity_counts_one_day_once(db_session):
    user = User(email="activity@example.com", name="Activity", password_hash="x")
    db_session.add(user)
    await db_session.commit()

    service = ProgressService(db_session)
    today = date(2026, 11, 22)
    await service.apply_activity(user.id, today)
    assert user.streak_days == 1
    await service.apply_activity(user.id, today)
    assert user.streak_days == 1
    await service.apply_activity(user.id, today + timedelta(days=1))
    assert user.streak_days == 2
    assert user.last_activity_date == today + timedelta(days=1)


@pytest.mark.asyncio
async def test_review_updates_user_progress_and_first_badge(
    client: AsyncClient, auth_headers, seed_quran_data, db_session
):
    from app.models.quran import Word

    word_id = (await db_session.execute(select(Word.id).limit(1))).scalar_one()
    r = await client.post(
        "/api/v1/srs/cards",
        json={"item_type": "vocabulary", "front": "f", "back": "b", "word_id": word_id},
        headers=auth_headers,
    )
    assert r.status_code == 201
    card_id = r.json()["id"]

    r = await client.post(
        "/api/v1/srs/review",
        json={"card_id": card_id, "rating": 4, "review_duration_ms": 1000},
        headers=auth_headers,
    )
    assert r.status_code == 200

    user = (await db_session.execute(select(User))).scalars().one()
    assert user.xp == 15
    assert user.streak_days == 1
    assert user.last_review_date is not None
    assert user.last_activity_date == user.last_review_date

    r = await client.get("/api/v1/progress/badges", headers=auth_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["total"] >= 5
    earned = {b["slug"]: b["earned"] for b in data["items"]}
    assert earned["first_review"] is True
    assert earned["reviews_100"] is False
    assert data["earned_count"] == 1


@pytest.mark.asyncio
async def test_first_custom_deck_badge(client: AsyncClient, auth_headers):
    await client.post("/api/v1/decks", json={"name": "My deck"}, headers=auth_headers)
    r = await client.get("/api/v1/progress/badges", headers=auth_headers)
    earned = {b["slug"]: b["earned"] for b in r.json()["items"]}
    assert earned["first_custom_deck"] is True


@pytest.mark.asyncio
async def test_badges_require_auth(client: AsyncClient):
    r = await client.get("/api/v1/progress/badges")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_srs_stats_use_user_streak(client: AsyncClient, auth_headers, seed_quran_data, db_session):
    user = (await db_session.execute(select(User))).scalars().one()
    user.streak_days = 7
    await db_session.commit()
    r = await client.get("/api/v1/srs/stats", headers=auth_headers)
    assert r.json()["streak_days"] == 7


@pytest.mark.asyncio
async def test_generated_decks_do_not_earn_the_custom_deck_badge(
    db_session, registered_user: dict
):
    user_id = int(registered_user["user"]["id"])
    db_session.add_all(
        [
            Deck(user_id=user_id, name="Starter Deck"),
            Deck(user_id=user_id, name="Lesson: Root قول"),
        ]
    )
    await db_session.commit()
    assert await ProgressService(db_session).check_and_award_badges(user_id) == []
