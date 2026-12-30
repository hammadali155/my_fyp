from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

from app.core.config import Settings


def settings_for(url: str) -> Settings:
    return Settings(_env_file=None, database_url=url)


def test_sqlite_url_is_unchanged():
    url = "sqlite+aiosqlite:///./jawhar.db"
    assert settings_for(url).database_url_asyncpg == url


def test_postgresql_url_gets_asyncpg_driver():
    assert settings_for("postgresql://user:pw@host:5432/db").database_url_asyncpg == (
        "postgresql+asyncpg://user:pw@host:5432/db"
    )


def test_postgres_url_gets_asyncpg_driver():
    assert settings_for("postgres://user:pw@host:5432/db").database_url_asyncpg == (
        "postgresql+asyncpg://user:pw@host:5432/db"
    )


def test_sslmode_is_mapped_to_asyncpg_ssl():
    url = settings_for(
        "postgresql://user:pw@host:5432/db?sslmode=require"
    ).database_url_asyncpg
    parts = urlsplit(url)
    assert parts.scheme == "postgresql+asyncpg"
    assert parse_qs(parts.query) == {"ssl": ["require"]}


def test_sslmode_is_mapped_with_other_query_parameters():
    url = settings_for(
        "postgresql+asyncpg://user:pw@host:5432/db?foo=bar&sslmode=require&baz=1"
    ).database_url_asyncpg
    assert parse_qs(urlsplit(url).query) == {
        "foo": ["bar"],
        "baz": ["1"],
        "ssl": ["require"],
    }


def test_existing_ssl_parameter_wins_over_sslmode():
    url = settings_for(
        "postgresql+asyncpg://user:pw@host:5432/db?sslmode=require&ssl=verify-full"
    ).database_url_asyncpg
    assert parse_qs(urlsplit(url).query) == {"ssl": ["verify-full"]}


def test_asyncpg_url_without_query_is_unchanged():
    url = "postgresql+asyncpg://user:pw@host:5432/db"
    assert settings_for(url).database_url_asyncpg == url


async def test_startup_leaves_postgres_tables_to_migrations(monkeypatch) -> None:
    from app.db import session

    class Engine:
        def begin(self):
            raise AssertionError("init_db must not create tables on PostgreSQL")

    monkeypatch.setattr(session, "engine", Engine())
    monkeypatch.setattr(session, "_settings", settings_for("postgresql://u:p@host:5432/db"))
    await session.init_db()
