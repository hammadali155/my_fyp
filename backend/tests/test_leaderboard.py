from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.models.user import User
from app.models.xp_event import XPEvent
from app.services.progress_service import utc_week_start


def week_start() -> datetime:
    return utc_week_start(datetime.now(UTC))


async def add_user(db_session, email: str, name: str, xp: int, active: bool = True) -> User:
    user = User(
        email=email,
        name=name,
        password_hash="x",
        xp=xp,
        is_active=active,
    )
    db_session.add(user)
    await db_session.flush()
    return user


async def add_event(db_session, user_id: int, amount: int, when: datetime) -> None:
    db_session.add(
        XPEvent(user_id=user_id, amount=amount, reason="review", created_at=when)
    )


@pytest.mark.asyncio
async def test_weekly_leaderboard_ranks_ledger_xp_in_utc_week(
    client: AsyncClient, auth_headers, db_session
):
    current = (await db_session.execute(select(User))).scalars().one()
    current.xp = 10
    alice = await add_user(db_session, "alice@example.com", "Alice", 100)
    bob = await add_user(db_session, "bob@example.com", "Bob", 200)
    inactive = await add_user(db_session, "inactive@example.com", "Inactive", 999, False)
    start = week_start()
    await add_event(db_session, current.id, 50, start + timedelta(hours=1))
    await add_event(db_session, current.id, 500, start - timedelta(days=1))
    await add_event(db_session, alice.id, 100, start + timedelta(days=2))
    await add_event(db_session, bob.id, 20, start + timedelta(days=3))
    await add_event(db_session, inactive.id, 999, start + timedelta(days=1))
    await db_session.commit()

    response = await client.get(
        "/api/v1/progress/leaderboard?period=weekly", headers=auth_headers
    )
    assert response.status_code == 200
    body = response.json()
    assert body["period"] == "weekly"
    assert body["week_start"] == start.date().isoformat()
    assert [(item["name"], item["xp"]) for item in body["entries"]] == [
        ("Alice", 100),
        ("Talib Ilm", 50),
        ("Bob", 20),
    ]
    assert [item["rank"] for item in body["entries"]] == [1, 2, 3]
    assert body["current_user"]["user_id"] == current.id
    assert body["current_user"]["rank"] == 2
    assert body["current_user"]["is_current_user"] is True


@pytest.mark.asyncio
async def test_all_time_leaderboard_ranks_users_xp_and_excludes_inactive(
    client: AsyncClient, auth_headers, db_session
):
    current = (await db_session.execute(select(User))).scalars().one()
    current.xp = 45
    await add_user(db_session, "alice@example.com", "Alice", 500)
    await add_user(db_session, "bob@example.com", "Bob", 10)
    await add_user(db_session, "inactive@example.com", "Inactive", 999, False)
    await db_session.commit()

    response = await client.get(
        "/api/v1/progress/leaderboard?period=all", headers=auth_headers
    )
    assert response.status_code == 200
    body = response.json()
    assert body["period"] == "all"
    assert body["week_start"] is None
    assert [(item["name"], item["xp"]) for item in body["entries"]] == [
        ("Alice", 500),
        ("Talib Ilm", 45),
        ("Bob", 10),
    ]


@pytest.mark.asyncio
async def test_leaderboard_includes_current_user_outside_top_limit(
    client: AsyncClient, auth_headers, db_session
):
    current = (await db_session.execute(select(User))).scalars().one()
    current.xp = 5
    await add_user(db_session, "alice@example.com", "Alice", 500)
    await add_user(db_session, "bob@example.com", "Bob", 300)
    await db_session.commit()

    response = await client.get(
        "/api/v1/progress/leaderboard?period=all&limit=1", headers=auth_headers
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["entries"]) == 1
    assert body["current_user"]["rank"] == 3
    assert body["current_user"]["xp"] == 5


@pytest.mark.asyncio
async def test_leaderboard_rejects_unknown_period_and_unauthenticated(
    client: AsyncClient, auth_headers
):
    bad = await client.get(
        "/api/v1/progress/leaderboard?period=monthly", headers=auth_headers
    )
    assert bad.status_code == 422
    missing = await client.get("/api/v1/progress/leaderboard")
    assert missing.status_code == 401
