from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, func, select

from app.models.badge import UserBadge
from app.models.challenge import DailyChallengeCompletion
from app.models.srs import SRSCard, SRSReviewLog
from app.models.user import User
from app.models.xp_event import XPEvent
from app.services.progress_service import ProgressService
from app.services.srs_service import SRSService


@pytest.mark.asyncio
async def test_undo_restores_exact_card_state_and_reverses_xp(
    db_session, registered_user: dict
) -> None:
    user_id = int(registered_user["user"]["id"])
    user = (await db_session.execute(select(User).where(User.id == user_id))).scalar_one()
    user.xp = 100
    user.streak_days = 3
    user.last_review_date = date(2026, 11, 29)
    user.last_activity_date = date(2026, 11, 29)

    due = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)
    card = SRSCard(
        user_id=user_id,
        item_type="root",
        front="كتب",
        back="to write",
        state="review",
        ease_factor=2.3,
        interval_days=5,
        repetitions=4,
        lapses=1,
        due_date=due,
    )
    db_session.add(card)
    await db_session.commit()

    service = SRSService(db_session)
    before = {
        "state": card.state,
        "due_date": card.due_date,
        "interval_days": card.interval_days,
        "ease_factor": card.ease_factor,
        "repetitions": card.repetitions,
        "lapses": card.lapses,
    }

    review = await service.submit_review(user_id, card.id, rating=3, review_duration_ms=1000)
    review_log = (
        await db_session.execute(
            select(SRSReviewLog).where(SRSReviewLog.card_id == card.id, SRSReviewLog.user_id == user_id)
        )
    ).scalar_one()

    await service.undo_review(user_id=user_id, review_log_id=review_log.id)
    await db_session.refresh(card)
    await db_session.refresh(user)
    await db_session.refresh(review_log)

    assert card.state == before["state"]
    got_due = card.due_date.replace(tzinfo=UTC) if card.due_date.tzinfo is None else card.due_date
    want_due = before["due_date"].replace(tzinfo=UTC) if before["due_date"].tzinfo is None else before["due_date"]
    assert got_due == want_due
    assert card.interval_days == before["interval_days"]
    assert card.ease_factor == pytest.approx(before["ease_factor"])
    assert card.repetitions == before["repetitions"]
    assert card.lapses == before["lapses"]
    assert review_log.undone is True
    assert review_log.previous_state == before["state"]
    log_due = review_log.previous_due_date.replace(tzinfo=UTC) if review_log.previous_due_date.tzinfo is None else review_log.previous_due_date
    assert log_due == want_due
    assert review_log.previous_interval_days == before["interval_days"]
    assert review_log.previous_ease_factor == pytest.approx(before["ease_factor"])
    assert review_log.previous_repetitions == before["repetitions"]
    assert review_log.previous_lapses == before["lapses"]
    assert user.xp == 100
    # recomputed from remaining activity - no remaining reviews means streak reset per compute_streak_update(None,...)
    assert user.streak_days == 0
    assert user.last_review_date is None

    xp_events = (await db_session.execute(select(func.coalesce(func.sum(XPEvent.amount), 0)).where(XPEvent.user_id == user_id))).scalar_one()
    assert int(xp_events) == 0
    assert review.card_id == card.id


@pytest.mark.asyncio
async def test_review_log_exposes_new_state_and_hides_it_after_undo(
    db_session, registered_user: dict
) -> None:
    user_id = int(registered_user["user"]["id"])
    card = SRSCard(
        user_id=user_id,
        item_type="root",
        front="قرأ",
        back="to read",
        state="new",
        ease_factor=2.5,
        interval_days=0,
        repetitions=0,
        lapses=0,
        due_date=datetime(2026, 11, 20, 12, 0, tzinfo=UTC),
    )
    db_session.add(card)
    await db_session.commit()

    service = SRSService(db_session)
    review = await service.submit_review(user_id, card.id, rating=4, review_duration_ms=500)

    logs = await service.get_review_log(user_id=user_id, card_id=card.id)
    assert len(logs) == 1
    assert logs[0].id == review.review_log_id
    assert logs[0].undone is False
    assert logs[0].new_state == review.new_state
    assert logs[0].new_state == "review"

    await service.undo_review(user_id=user_id, review_log_id=review.review_log_id)
    logs_after = await service.get_review_log(user_id=user_id, card_id=card.id)
    assert len(logs_after) == 1
    assert logs_after[0].undone is True
    assert logs_after[0].new_state is None


async def _new_card(db_session, user_id: int) -> SRSCard:
    card = SRSCard(user_id=user_id, item_type="root", front="علم", back="to know")
    db_session.add(card)
    await db_session.commit()
    return card


@pytest.mark.asyncio
async def test_only_the_latest_review_of_a_card_can_be_undone(
    db_session, registered_user: dict
) -> None:
    user_id = int(registered_user["user"]["id"])
    card = await _new_card(db_session, user_id)
    service = SRSService(db_session)
    first = await service.submit_review(user_id, card.id, 3, None)
    second = await service.submit_review(user_id, card.id, 3, None)

    with pytest.raises(HTTPException) as refused:
        await service.undo_review(user_id, first.review_log_id)
    assert refused.value.status_code == 409

    await service.undo_review(user_id, second.review_log_id)
    await db_session.refresh(card)
    assert card.repetitions == 1
    assert card.last_reviewed_at is not None
    await service.undo_review(user_id, first.review_log_id)
    await db_session.refresh(card)
    assert card.repetitions == 0
    assert card.last_reviewed_at is None


@pytest.mark.asyncio
async def test_undone_review_leaves_stats_and_badge_counts(
    db_session, registered_user: dict
) -> None:
    user_id = int(registered_user["user"]["id"])
    card = await _new_card(db_session, user_id)
    service = SRSService(db_session)
    review = await service.submit_review(user_id, card.id, 3, None)
    await service.undo_review(user_id, review.review_log_id)
    assert (await service.get_stats(user_id)).reviews_today == 0

    await db_session.execute(delete(UserBadge).where(UserBadge.user_id == user_id))
    assert await ProgressService(db_session).check_and_award_badges(user_id) == []


@pytest.mark.asyncio
async def test_undo_keeps_streak_earned_by_the_daily_challenge(
    db_session, registered_user: dict
) -> None:
    user_id = int(registered_user["user"]["id"])
    today = datetime.now(UTC).date()
    db_session.add(
        DailyChallengeCompletion(
            user_id=user_id, challenge_date=today, challenge_key=f"daily-{today}", score=1
        )
    )
    card = await _new_card(db_session, user_id)
    service = SRSService(db_session)
    review = await service.submit_review(user_id, card.id, 3, None)
    await service.undo_review(user_id, review.review_log_id)
    user = (await db_session.execute(select(User).where(User.id == user_id))).scalar_one()
    assert user.streak_days == 1
    assert user.last_activity_date == today
