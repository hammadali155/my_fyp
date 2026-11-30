from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.models.srs import SRSCard
from app.services.srs_service import SRSService


@pytest.mark.asyncio
async def test_daily_new_card_cap_blocks_extra_new_cards_but_not_reviews(
    db_session, registered_user: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    user_id = int(registered_user["user"]["id"])
    monkeypatch.setattr("app.services.srs_service.settings.srs_daily_new_cards_limit", 1)

    now = datetime.now(UTC)
    due = now - timedelta(minutes=5)
    new_cards = [
        SRSCard(
            user_id=user_id,
            item_type="root",
            front=f"front-{i}",
            back=f"back-{i}",
            state="new",
            ease_factor=2.5,
            interval_days=0,
            repetitions=0,
            lapses=0,
            due_date=due,
        )
        for i in range(2)
    ]
    review_card = SRSCard(
        user_id=user_id,
        item_type="root",
        front="review-front",
        back="review-back",
        state="review",
        ease_factor=2.5,
        interval_days=2,
        repetitions=2,
        lapses=0,
        due_date=due,
    )
    db_session.add_all([*new_cards, review_card])
    await db_session.commit()

    queue = await SRSService(db_session).get_due_queue(user_id=user_id, limit=20)

    states = [c.state for c in queue.cards]
    assert states.count("new") == 1
    assert "review" in states
    assert len(queue.cards) == 2
