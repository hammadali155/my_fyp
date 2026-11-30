from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import func, select

from app.models.srs import SRSCard, SRSReviewLog
from app.models.user import User
from app.models.xp_event import XPEvent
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
