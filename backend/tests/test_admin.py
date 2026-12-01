from __future__ import annotations

import importlib.util
import logging
import sqlite3
import sys
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from alembic import command
from app.core.config import get_settings
from app.core.deps import AdminUser, get_db
from app.core.security import create_access_token
from app.models.user import User

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent


def load_create_admin_module():
    path = ROOT_DIR / "scripts" / "create_admin.py"
    spec = importlib.util.spec_from_file_location("create_admin", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["create_admin"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
async def guard_client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    guard_app = FastAPI()

    @guard_app.get("/admin-probe")
    async def probe(user: AdminUser) -> dict[str, str]:
        return {"role": user.role}

    async def _get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    guard_app.dependency_overrides[get_db] = _get_db
    async with AsyncClient(
        transport=ASGITransport(app=guard_app), base_url="http://testserver"
    ) as ac:
        yield ac


async def make_user(db_session: AsyncSession, email: str, role: str) -> User:
    from app.core.security import hash_password

    user = User(
        email=email,
        name="Test User",
        password_hash=hash_password("SecurePassword123!"),
        role=role,
    )
    db_session.add(user)
    await db_session.flush()
    await db_session.refresh(user)
    return user


@pytest.mark.asyncio
async def test_registration_cannot_set_role(client: AsyncClient):
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "selfpromote@example.com",
            "name": "Would Be Admin",
            "password": "SecurePassword123!",
            "role": "admin",
        },
    )
    assert response.status_code == 201
    assert response.json()["user"]["role"] == "user"


@pytest.mark.asyncio
async def test_admin_guard_denies_normal_user(
    guard_client: AsyncClient, db_session: AsyncSession
):
    user = await make_user(db_session, "learner@example.com", "user")
    token = create_access_token(subject=user.id)
    response = await guard_client.get(
        "/admin-probe", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_admin_guard_allows_admin(
    guard_client: AsyncClient, db_session: AsyncSession
):
    admin = await make_user(db_session, "admin@example.com", "admin")
    token = create_access_token(subject=admin.id)
    response = await guard_client.get(
        "/admin-probe", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert response.json() == {"role": "admin"}


@pytest.mark.asyncio
async def test_admin_guard_requires_authentication(guard_client: AsyncClient):
    response = await guard_client.get("/admin-probe")
    assert response.status_code == 401


def test_role_migration_preserves_existing_users(monkeypatch, tmp_path):
    db_path = tmp_path / "scratch.db"
    cache_logger = logging.getLogger("jawhar.core.cache")
    cache_logger.disabled = False
    settings = get_settings()
    monkeypatch.setattr(settings, "database_url", f"sqlite+aiosqlite:///{db_path}")
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))

    command.upgrade(config, "2f9c1a7e4b6d")
    with sqlite3.connect(db_path) as conn:
        for email, role in (
            ("learner@example.com", "user"),
            ("admin@example.com", "admin"),
            ("legacy@example.com", "editor"),
        ):
            conn.execute(
                "INSERT INTO users (email, name, password_hash, role, native_lang, "
                "ui_lang, level, streak_days, xp, is_active, onb_complete, "
                "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
                "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
                (email, "Legacy User", "hash", role, "en", "en", "beginner", 0, 0, 1, 0),
            )

    command.upgrade(config, "head")
    assert cache_logger.disabled is False
    with sqlite3.connect(db_path) as conn:
        roles = dict(conn.execute("SELECT email, role FROM users"))
        assert roles["learner@example.com"] == "user"
        assert roles["admin@example.com"] == "admin"
        assert roles["legacy@example.com"] == "user"
        tables = {
            row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert "admin_audit" in tables
        assert "visible" in {row[1] for row in conn.execute("PRAGMA table_info(lessons)")}
        assert "ck_users_role" in conn.execute(
            "SELECT sql FROM sqlite_master WHERE name='users'"
        ).fetchone()[0]

    command.downgrade(config, "c4d8e1f2a3b5")
    with sqlite3.connect(db_path) as conn:
        assert "admin_audit" not in {
            row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert "visible" not in {row[1] for row in conn.execute("PRAGMA table_info(lessons)")}
        assert dict(conn.execute("SELECT email, role FROM users"))["admin@example.com"] == "admin"

    command.upgrade(config, "head")


def test_create_admin_script_refuses_unsafe_urls():
    module = load_create_admin_module()
    assert module.assert_safe_database_url("sqlite+aiosqlite:///./jawhar.db") is None
    for url in (
        "postgresql+asyncpg://user:pw@prod-db.example.com/jawhar",
        "postgresql+asyncpg://user:pw@remote.example.com/jawhar",
    ):
        with pytest.raises(module.UnsafeDatabaseError):
            module.assert_safe_database_url(url)


@pytest.mark.asyncio
async def test_create_admin_script_bootstrap_and_explicit_promotion(
    db_session: AsyncSession,
):
    module = load_create_admin_module()
    admin = await module.create_admin_account(
        db_session, "bootstrap@example.com", "BootstrapPass123!", name="Site Admin"
    )
    assert admin.role == "admin"
    with pytest.raises(module.AdminExistsError):
        await module.create_admin_account(
            db_session, "bootstrap@example.com", "AnotherPass123!"
        )
    promoted = await module.create_admin_account(
        db_session, "bootstrap@example.com", "AnotherPass123!", promote=True
    )
    assert promoted.id == admin.id
    assert promoted.role == "admin"


ADMIN_GET_ROUTES = (
    "/api/v1/admin/users",
    "/api/v1/admin/content/lessons",
    "/api/v1/admin/audit",
)


@pytest.fixture
async def admin_headers(client: AsyncClient, db_session: AsyncSession) -> dict[str, str]:
    await make_user(db_session, "siteadmin@example.com", "admin")
    await db_session.commit()
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "siteadmin@example.com", "password": "SecurePassword123!"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['tokens']['access_token']}"}


def collect_keys(value: object) -> set[str]:
    if isinstance(value, dict):
        keys = set(value)
        for nested in value.values():
            keys.update(collect_keys(nested))
        return keys
    if isinstance(value, list):
        keys: set[str] = set()
        for nested in value:
            keys.update(collect_keys(nested))
        return keys
    return set()


@pytest.mark.asyncio
async def test_learner_cannot_read_admin_overview(
    client: AsyncClient, auth_headers: dict[str, str]
):
    for route in ADMIN_GET_ROUTES:
        response = await client.get(route, headers=auth_headers)
        assert response.status_code == 403


@pytest.mark.asyncio
async def test_admin_overview_is_read_only_and_has_no_secrets(
    client: AsyncClient, admin_headers: dict[str, str], db_session: AsyncSession
):
    from app.models.path import Lesson

    db_session.add(
        Lesson(
            title="Form I: fa'ala",
            module="sarf",
            level="beginner",
            sequence=1,
            content_json={"steps": []},
            root="كتب",
        )
    )
    await db_session.commit()

    for route in ADMIN_GET_ROUTES:
        response = await client.get(route, headers=admin_headers)
        assert response.status_code == 200, route
        keys = collect_keys(response.json())
        assert not keys & {
            "password_hash",
            "token",
            "tokens",
            "access_token",
            "refresh_token",
            "token_hash",
        }

    users = (await client.get(ADMIN_GET_ROUTES[0], headers=admin_headers)).json()
    assert users["total"] >= 1
    assert any(user["email"] == "siteadmin@example.com" for user in users["items"])

    lessons = (await client.get(ADMIN_GET_ROUTES[1], headers=admin_headers)).json()
    assert lessons["total"] == 1
    assert lessons["items"][0]["title"] == "Form I: fa'ala"
    assert lessons["items"][0]["visible"] is True


@pytest.mark.asyncio
async def test_every_admin_audit_entry_records_the_mutation(
    client: AsyncClient, admin_headers: dict[str, str], db_session: AsyncSession
):
    from app.services.admin_service import AdminService

    admin = (
        await db_session.execute(select(User).where(User.email == "siteadmin@example.com"))
    ).scalar_one()
    service = AdminService(db_session)
    await service.record_audit(
        admin.id,
        "lesson_visibility",
        "lesson",
        42,
        {"from": True, "to": False},
    )
    response = await client.get("/api/v1/admin/audit", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    entry = body["items"][0]
    assert entry["admin_id"] == admin.id
    assert entry["action"] == "lesson_visibility"
    assert entry["target_type"] == "lesson"
    assert entry["target_id"] == 42
    assert entry["details_json"] == {"from": True, "to": False}


async def seed_admin_lesson(db_session: AsyncSession, title: str = "Form I: fa'ala"):
    from app.models.path import Lesson

    lesson = Lesson(
        title=title,
        module="sarf",
        level="beginner",
        sequence=1,
        content_json={"steps": ["Put the root letters on the pattern"]},
        root="كتب",
    )
    db_session.add(lesson)
    await db_session.commit()
    await db_session.refresh(lesson)
    return lesson


@pytest.mark.asyncio
async def test_learner_cannot_change_lesson_visibility(
    client: AsyncClient, auth_headers: dict[str, str], db_session: AsyncSession
):
    lesson = await seed_admin_lesson(db_session)
    response = await client.patch(
        f"/api/v1/admin/content/lessons/{lesson.id}/visibility",
        json={"visible": False},
        headers=auth_headers,
    )
    assert response.status_code == 403
    await db_session.refresh(lesson)
    assert lesson.visible is True


@pytest.mark.asyncio
async def test_admin_can_toggle_lesson_visibility_and_audit_it(
    client: AsyncClient, admin_headers: dict[str, str], db_session: AsyncSession
):
    lesson = await seed_admin_lesson(db_session)
    url = f"/api/v1/admin/content/lessons/{lesson.id}/visibility"

    hidden = await client.patch(url, json={"visible": False}, headers=admin_headers)
    assert hidden.status_code == 200
    assert hidden.json()["visible"] is False

    restored = await client.patch(url, json={"visible": True}, headers=admin_headers)
    assert restored.status_code == 200
    assert restored.json()["visible"] is True

    lessons = (await client.get("/api/v1/admin/content/lessons", headers=admin_headers)).json()
    assert lessons["items"][0]["visible"] is True

    audit = (await client.get("/api/v1/admin/audit", headers=admin_headers)).json()
    assert audit["total"] == 2
    assert [entry["details_json"]["to"] for entry in audit["items"]] == [True, False]


@pytest.mark.asyncio
async def test_visibility_patch_is_the_only_admin_mutation(
    client: AsyncClient,
    admin_headers: dict[str, str],
    db_session: AsyncSession,
    seed_quran_data: None,
):
    from app.models.quran import NahwAnnotation, Verse, Word

    db_session.add(NahwAnnotation(verse_id=1, token_index=1, role="مبتدأ", irab="مرفوع"))
    lesson = await seed_admin_lesson(db_session, title="Original title")
    original_json = dict(lesson.content_json)
    before = {
        "verses": (await db_session.execute(select(func.count()).select_from(Verse))).scalar_one(),
        "words": (await db_session.execute(select(func.count()).select_from(Word))).scalar_one(),
        "nahw": (
            await db_session.execute(select(func.count()).select_from(NahwAnnotation))
        ).scalar_one(),
    }

    response = await client.patch(
        f"/api/v1/admin/content/lessons/{lesson.id}/visibility",
        json={
            "visible": False,
            "title": "Hacked title",
            "content_json": {"steps": ["tampered"]},
            "root": "خرب",
        },
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json()["visible"] is False

    await db_session.refresh(lesson)
    assert lesson.title == "Original title"
    assert lesson.content_json == original_json
    assert lesson.root == "كتب"
    after = {
        "verses": (await db_session.execute(select(func.count()).select_from(Verse))).scalar_one(),
        "words": (await db_session.execute(select(func.count()).select_from(Word))).scalar_one(),
        "nahw": (
            await db_session.execute(select(func.count()).select_from(NahwAnnotation))
        ).scalar_one(),
    }
    assert after == before

    for path in (
        "/api/v1/admin/content/verses/1",
        "/api/v1/admin/content/words/1",
        "/api/v1/admin/content/nahw_annotations/1",
    ):
        rejected = await client.patch(path, json={"text_uthmani": "x"}, headers=admin_headers)
        assert rejected.status_code in {404, 405}


@pytest.mark.asyncio
async def test_visibility_patch_validation(
    client: AsyncClient, admin_headers: dict[str, str], db_session: AsyncSession
):
    lesson = await seed_admin_lesson(db_session)
    url = f"/api/v1/admin/content/lessons/{lesson.id}/visibility"

    assert (await client.patch(url, json={}, headers=admin_headers)).status_code == 422
    assert (
        await client.patch(url, json={"visible": "yes"}, headers=admin_headers)
    ).status_code == 422
    assert (
        await client.patch(
            "/api/v1/admin/content/lessons/999999/visibility",
            json={"visible": False},
            headers=admin_headers,
        )
    ).status_code == 404
    assert (await client.patch(url, json={"visible": False})).status_code == 401
