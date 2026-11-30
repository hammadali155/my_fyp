from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models.srs import SRSCard
from app.models.user import User
from app.services.srs_service import SRSService


def _card(*, user_id: int, state: str = "new", due: datetime | None = None, suspended: bool = False) -> SRSCard:
    return SRSCard(
        user_id=user_id,
        item_type="root",
        front="كتب",
        back="to write",
        state=state,
        ease_factor=2.5,
        interval_days=0,
        repetitions=0,
        lapses=0,
        due_date=due or datetime.now(UTC) - timedelta(minutes=1),
        suspended=suspended,
        suspended_at=datetime.now(UTC) if suspended else None,
    )


@pytest.mark.asyncio
async def test_suspended_card_excluded_from_due_but_counted_in_stats(
    db_session, registered_user: dict
) -> None:
    user_id = int(registered_user["user"]["id"])
    due = datetime.now(UTC) - timedelta(days=1)
    active = _card(user_id=user_id, state="review", due=due, suspended=False)
    active.interval_days = 3
    suspended = _card(user_id=user_id, state="review", due=due, suspended=True)
    suspended.interval_days = 3
    db_session.add_all([active, suspended])
    await db_session.commit()

    service = SRSService(db_session)
    queue = await service.get_due_queue(user_id=user_id)
    stats = await service.get_stats(user_id=user_id)

    assert [c.id for c in queue.cards] == [active.id]
    assert stats.total_cards == 2
    assert stats.review_cards == 2
    assert stats.due_now == 1
