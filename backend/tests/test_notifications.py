from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession


async def _seed_badge(db: AsyncSession, slug: str = "first_review", label: str = "First Review"):
    from app.models.badge import Badge

    badge = Badge(slug=slug, label=label, criteria_json={"type": "reviews", "value": 1})
    db.add(badge)
    await db.flush()
    return badge


async def _trigger_badge(db: AsyncSession, user_id: int):
    from app.services.notification_service import NotificationService

    badge = await _seed_badge(db)
    return await NotificationService(db).notify_badge_earned(user_id=user_id, badge_id=badge.id)


async def _other_headers(client: AsyncClient) -> dict[str, str]:
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "other@example.com",
            "name": "Other User",
            "password": "SecurePassword123!",
            "native_lang": "en",
            "ui_lang": "en",
            "level": "beginner",
        },
    )
    token = response.json()["tokens"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_settings_default_to_in_app_only(client: AsyncClient, auth_headers):
    r = await client.get("/api/v1/notifications/settings", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["in_app_enabled"] is True
    assert body["email_enabled"] is False
    assert body["push_enabled"] is False
    assert body["reminder_time"] is None

    r = await client.get("/api/v1/notifications/settings", headers=auth_headers)
    assert r.json()["id"] == body["id"]


@pytest.mark.asyncio
async def test_patch_settings_persists_channels_and_reminder_time(client: AsyncClient, auth_headers):
    r = await client.patch(
        "/api/v1/notifications/settings",
        json={
            "in_app_enabled": False,
            "email_enabled": True,
            "push_enabled": True,
            "reminder_time": "20:30",
        },
        headers=auth_headers,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["in_app_enabled"] is False
    assert body["email_enabled"] is True
    assert body["push_enabled"] is True
    assert body["reminder_time"] == "20:30"

    r = await client.get("/api/v1/notifications/settings", headers=auth_headers)
    assert r.json() == body

    r = await client.patch(
        "/api/v1/notifications/settings",
        json={"reminder_time": None},
        headers=auth_headers,
    )
    assert r.status_code == 200
    assert r.json()["reminder_time"] is None
    assert r.json()["in_app_enabled"] is False


@pytest.mark.asyncio
async def test_badge_trigger_creates_one_idempotent_notification(
    client: AsyncClient, auth_headers, registered_user: dict, db_session: AsyncSession
):
    from app.services.notification_service import NotificationService

    badge = await _seed_badge(db_session)
    service = NotificationService(db_session)
    created = await service.notify_badge_earned(
        user_id=registered_user["user"]["id"], badge_id=badge.id
    )
    again = await service.notify_badge_earned(
        user_id=registered_user["user"]["id"], badge_id=badge.id
    )
    assert again.id == created.id

    r = await client.get("/api/v1/notifications", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    assert body["unread_count"] == 1
    item = body["items"][0]
    assert item["id"] == created.id
    assert item["type"] == "badge_earned"
    assert item["title"] == "Badge unlocked"
    assert item["body"] == "You earned the First Review badge."
    assert item["data_json"]["badge_slug"] == "first_review"
    assert item["related_id"] == created.related_id
    assert item["read_at"] is None
    assert item["created_at"] is not None


@pytest.mark.asyncio
async def test_other_users_notification_is_hidden_and_unreachable(
    client: AsyncClient, auth_headers, registered_user: dict, db_session: AsyncSession
):
    created = await _trigger_badge(db_session, registered_user["user"]["id"])
    other_headers = await _other_headers(client)

    r = await client.get("/api/v1/notifications", headers=other_headers)
    assert r.status_code == 200
    assert r.json()["total"] == 0

    r = await client.post(f"/api/v1/notifications/{created.id}/read", headers=other_headers)
    assert r.status_code == 404

    r = await client.delete(f"/api/v1/notifications/{created.id}", headers=other_headers)
    assert r.status_code == 404

    r = await client.get("/api/v1/notifications", headers=auth_headers)
    assert r.json()["total"] == 1
    assert r.json()["items"][0]["read_at"] is None


@pytest.mark.asyncio
async def test_mark_read_and_delete_own_notification(
    client: AsyncClient, auth_headers, registered_user: dict, db_session: AsyncSession
):
    created = await _trigger_badge(db_session, registered_user["user"]["id"])

    r = await client.post(f"/api/v1/notifications/{created.id}/read", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["read_at"] is not None
    assert r.json()["id"] == created.id

    r = await client.get("/api/v1/notifications", headers=auth_headers)
    assert r.json()["unread_count"] == 0

    r = await client.delete(f"/api/v1/notifications/{created.id}", headers=auth_headers)
    assert r.status_code == 204

    r = await client.get("/api/v1/notifications", headers=auth_headers)
    assert r.json()["total"] == 0

    r = await client.delete(f"/api/v1/notifications/{created.id}", headers=auth_headers)
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_in_app_opt_out_suppresses_badge_notification(
    client: AsyncClient, auth_headers, registered_user: dict, db_session: AsyncSession
):
    r = await client.patch(
        "/api/v1/notifications/settings",
        json={"in_app_enabled": False},
        headers=auth_headers,
    )
    assert r.status_code == 200

    await _trigger_badge(db_session, registered_user["user"]["id"])

    r = await client.get("/api/v1/notifications", headers=auth_headers)
    assert r.json()["total"] == 0


@pytest.mark.asyncio
async def test_notification_routes_require_auth(client: AsyncClient):
    assert (await client.get("/api/v1/notifications/settings")).status_code == 401
    assert (await client.patch("/api/v1/notifications/settings", json={})).status_code == 401
    assert (await client.get("/api/v1/notifications")).status_code == 401
    assert (await client.post("/api/v1/notifications/1/read")).status_code == 401
    assert (await client.delete("/api/v1/notifications/1")).status_code == 401


@pytest.mark.asyncio
async def test_settings_reject_invalid_values(client: AsyncClient, auth_headers):
    r = await client.patch(
        "/api/v1/notifications/settings",
        json={"reminder_time": "25:00"},
        headers=auth_headers,
    )
    assert r.status_code == 422

    r = await client.patch(
        "/api/v1/notifications/settings",
        json={"in_app_enabled": "yes"},
        headers=auth_headers,
    )
    assert r.status_code == 422

    r = await client.get("/api/v1/notifications?limit=0", headers=auth_headers)
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_badge_award_queues_in_app_notification(
    client: AsyncClient, auth_headers, seed_quran_data, db_session: AsyncSession
):
    from sqlalchemy import select

    from app.models.quran import Word

    word_id = (await db_session.execute(select(Word.id).limit(1))).scalar_one()
    created = await client.post(
        "/api/v1/srs/cards",
        json={"item_type": "vocabulary", "front": "f", "back": "b", "word_id": word_id},
        headers=auth_headers,
    )
    assert created.status_code == 201
    card_id = created.json()["id"]
    review = await client.post(
        "/api/v1/srs/review",
        json={"card_id": card_id, "rating": 4, "review_duration_ms": 1000},
        headers=auth_headers,
    )
    assert review.status_code == 200

    inbox = await client.get("/api/v1/notifications", headers=auth_headers)
    assert inbox.status_code == 200
    body = inbox.json()
    assert body["total"] >= 1
    badge_items = [item for item in body["items"] if item["type"] == "badge_earned"]
    assert len(badge_items) == 1
    assert badge_items[0]["title"] == "Badge unlocked"
    assert badge_items[0]["data_json"]["badge_slug"] == "first_review"


@pytest.mark.asyncio
async def test_badge_award_respects_in_app_opt_out(
    client: AsyncClient, auth_headers, seed_quran_data, db_session: AsyncSession
):
    from sqlalchemy import select

    from app.models.quran import Word

    opt_out = await client.patch(
        "/api/v1/notifications/settings",
        json={"in_app_enabled": False},
        headers=auth_headers,
    )
    assert opt_out.status_code == 200

    word_id = (await db_session.execute(select(Word.id).limit(1))).scalar_one()
    created = await client.post(
        "/api/v1/srs/cards",
        json={"item_type": "vocabulary", "front": "f", "back": "b", "word_id": word_id},
        headers=auth_headers,
    )
    assert created.status_code == 201
    review = await client.post(
        "/api/v1/srs/review",
        json={"card_id": created.json()["id"], "rating": 4, "review_duration_ms": 1000},
        headers=auth_headers,
    )
    assert review.status_code == 200

    inbox = await client.get("/api/v1/notifications", headers=auth_headers)
    assert inbox.status_code == 200
    assert inbox.json()["total"] == 0
