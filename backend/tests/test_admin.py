from __future__ import annotations

import importlib.util
import sqlite3
import sys
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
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

    command.downgrade(config, "-1")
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
