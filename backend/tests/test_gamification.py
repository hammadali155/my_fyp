from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.models.badge import UserBadge
from app.models.challenge import DailyChallengeCompletion
from app.models.path import QuizAttempt, UserLesson
from app.models.quran import Surah, Verse, Word
from app.models.user import User
from app.models.xp_event import XPEvent
from app.services.challenge_service import (
    ChallengeService,
    challenge_key_for_date,
    challenge_seed,
    pick_distractor_roots,
)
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
    assert events[0].reason == "srs_review"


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


def test_challenge_seed_is_stable_and_date_scoped():
    day = date(2026, 11, 30)
    assert challenge_key_for_date(day) == "daily-2026-11-30"
    assert challenge_seed(day, "daily-2026-11-30") == challenge_seed(day, "daily-2026-11-30")
    assert challenge_seed(day, "daily-2026-11-30") != challenge_seed(day, "other")
    assert challenge_seed(day, "daily-2026-11-30") != challenge_seed(day + timedelta(days=1), "daily-2026-12-01")


def test_distractor_roots_are_deterministic_distinct_and_exclude_answer():
    roots = ["باب", "رحم", "حمد", "علم", "كتب", "نور"]
    first = pick_distractor_roots("رحم", roots, 42)
    assert first == pick_distractor_roots("رحم", roots, 42)
    assert len(first) == len(set(first)) == 3
    assert "رحم" not in first


@pytest.mark.asyncio
async def test_daily_challenge_is_corpus_derived_and_repeatable(
    client: AsyncClient, auth_headers, seed_quran_data, db_session
):
    day = date(2026, 11, 30)
    key = challenge_key_for_date(day)
    service = ChallengeService(db_session)
    first = await service.build_challenge(day, key)
    second = await service.build_challenge(day, key)
    assert (first.word_id, first.surah_number, first.ayah_number) == (
        second.word_id,
        second.surah_number,
        second.ayah_number,
    )
    assert [option.id for option in first.options] == [
        option.id for option in second.options
    ]

    word = (
        await db_session.execute(select(Word).where(Word.id == first.word_id))
    ).scalar_one()
    assert word.text_uthmani == first.word_text
    verse = (
        await db_session.execute(
            select(Verse)
            .join(Surah, Surah.id == Verse.surah_id)
            .where(Surah.number == first.surah_number, Verse.ayah_number == first.ayah_number)
        )
    ).scalar_one()
    assert verse.id == first.verse_id
    assert verse.text_uthmani == first.verse_text_uthmani
    option_ids = [option.id for option in first.options]
    assert len(option_ids) == len(set(option_ids)) == 4
    for option_id in option_ids:
        exists = (
            await db_session.execute(select(Word.id).where(Word.id == int(option_id)))
        ).scalar_one_or_none()
        assert exists == int(option_id)
    assert "correct_option_id" not in first.model_dump()

    response = await client.get("/api/v1/challenges/daily", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["challenge_date"] == datetime.now(UTC).date().isoformat()


@pytest.mark.asyncio
async def test_daily_challenge_completion_is_graded_and_idempotent(
    client: AsyncClient, auth_headers, seed_quran_data, db_session
):
    user = (await db_session.execute(select(User))).scalars().one()
    today = datetime.now(UTC).date()
    key = challenge_key_for_date(today)
    challenge = await ChallengeService(db_session).build_challenge(today, key, user.id)
    root = (await db_session.execute(select(Word.root).where(Word.id == challenge.word_id))).scalar_one()
    answer = next(option.id for option in challenge.options if option.text == root)

    response = await client.post(
        "/api/v1/challenges/daily/complete",
        json={"challenge_key": key, "option_id": answer},
        headers=auth_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["correct"] is True
    assert body["score"] == 1
    assert body["xp_awarded"] == 20
    assert body["already_completed"] is False

    rows = (
        await db_session.execute(
            select(DailyChallengeCompletion).where(DailyChallengeCompletion.user_id == user.id)
        )
    ).scalars().all()
    assert len(rows) == 1
    assert rows[0].challenge_date == today
    assert rows[0].challenge_key == key
    events = (
        await db_session.execute(
            select(XPEvent).where(XPEvent.user_id == user.id, XPEvent.reason == "challenge")
        )
    ).scalars().all()
    assert len(events) == 1
    assert events[0].amount == 20

    replay = await client.post(
        "/api/v1/challenges/daily/complete",
        json={"challenge_key": key, "option_id": answer},
        headers=auth_headers,
    )
    assert replay.status_code == 200
    assert replay.json()["already_completed"] is True
    assert replay.json()["xp_awarded"] == 0
    assert (
        await db_session.execute(
            select(func.count())
            .select_from(DailyChallengeCompletion)
            .where(DailyChallengeCompletion.user_id == user.id)
        )
    ).scalar_one() == 1


@pytest.mark.asyncio
async def test_daily_challenge_rejects_bad_option_and_key(
    client: AsyncClient, auth_headers, seed_quran_data
):
    bad_key = await client.post(
        "/api/v1/challenges/daily/complete",
        json={"challenge_key": "not-today", "option_id": "1"},
        headers=auth_headers,
    )
    assert bad_key.status_code == 422
    key = challenge_key_for_date(datetime.now(UTC).date())
    bad_option = await client.post(
        "/api/v1/challenges/daily/complete",
        json={"challenge_key": key, "option_id": "999999"},
        headers=auth_headers,
    )
    assert bad_option.status_code == 422


@pytest.mark.asyncio
async def test_gamification_badges_follow_existing_events(
    client: AsyncClient, auth_headers, seed_quran_data, db_session
):
    user = (await db_session.execute(select(User))).scalars().one()
    start = utc_week_start(datetime.now(UTC))
    db_session.add_all(
        [
            UserLesson(
                user_id=user.id,
                lesson_id=1,
                status="completed",
                completed_at=start + timedelta(hours=2),
            ),
            QuizAttempt(
                user_id=user.id,
                lesson_id=1,
                kind="lesson",
                seed=7,
                questions_json=[],
                answer_key_json=[],
                status="submitted",
                score=5,
                total=5,
                completed_at=start + timedelta(hours=3),
            ),
            XPEvent(user_id=user.id, amount=120, reason="lesson", created_at=start + timedelta(hours=4)),
        ]
    )
    for offset in range(3):
        db_session.add(
            DailyChallengeCompletion(
                user_id=user.id,
                challenge_date=start.date() + timedelta(days=offset),
                challenge_key=challenge_key_for_date(start.date() + timedelta(days=offset)),
                score=1,
            )
        )
    await db_session.commit()

    service = ProgressService(db_session)
    awarded = await service.check_and_award_badges(user.id)
    assert "first_lesson" in awarded
    assert "perfect_quiz" in awarded
    assert "weekly_xp_100" in awarded
    assert "challenge_3" in awarded
    assert await service.check_and_award_badges(user.id) == []

    badges = (await client.get("/api/v1/progress/badges", headers=auth_headers)).json()
    earned = {item["slug"]: item["earned"] for item in badges["items"]}
    assert badges["total"] >= 9
    assert all(earned[slug] for slug in ("first_lesson", "perfect_quiz", "weekly_xp_100", "challenge_3"))


async def test_daily_challenge_xp_counts_toward_total(
    client, auth_headers, seed_quran_data
) -> None:
    daily = (await client.get("/api/v1/challenges/daily", headers=auth_headers)).json()
    done = await client.post(
        "/api/v1/challenges/daily/complete",
        json={"challenge_key": daily["challenge_key"], "option_id": daily["options"][0]["id"]},
        headers=auth_headers,
    )
    assert done.status_code == 200
    summary = (await client.get("/api/v1/progress/summary", headers=auth_headers)).json()
    assert summary["xp_total"] == summary["xp_weekly"] == done.json()["xp_awarded"]
