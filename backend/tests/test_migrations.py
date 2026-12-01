from __future__ import annotations

import sqlite3
from pathlib import Path

from alembic.config import Config

from alembic import command
from app.core.config import get_settings

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _table_sql(db_path: Path, table: str) -> str:
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE name = ?", (table,)
        ).fetchone()
    assert row is not None, f"{table} not found"
    return row[0]


def _index_names(db_path: Path, table: str) -> set[str]:
    with sqlite3.connect(db_path) as conn:
        return {
            name
            for (name,) in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = ?",
                (table,),
            )
        }


def test_srs_integrity_migration_downgrade_removes_checks(monkeypatch, tmp_path):
    db_path = tmp_path / "scratch.db"
    settings = get_settings()
    monkeypatch.setattr(settings, "database_url", f"sqlite+aiosqlite:///{db_path}")
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))

    command.upgrade(config, "af458d94019b")
    assert "ck_srs_cards_state" in _table_sql(db_path, "srs_cards")
    assert "ck_srs_review_logs_rating" in _table_sql(db_path, "srs_review_logs")

    command.downgrade(config, "b7224c79c2f2")
    assert "ck_srs_cards_state" not in _table_sql(db_path, "srs_cards")
    assert "ck_srs_review_logs_rating" not in _table_sql(db_path, "srs_review_logs")
    assert "uq_srs_cards_user_deck_word_type" in _index_names(db_path, "srs_cards")

    command.upgrade(config, "head")
    assert "ck_srs_cards_state" in _table_sql(db_path, "srs_cards")
    assert "ck_srs_review_logs_rating" in _table_sql(db_path, "srs_review_logs")


def test_refresh_token_tz_migration_roundtrip(monkeypatch, tmp_path):
    db_path = tmp_path / "refresh_tz.db"
    settings = get_settings()
    monkeypatch.setattr(settings, "database_url", f"sqlite+aiosqlite:///{db_path}")
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))

    command.upgrade(config, "d1e2f3a4b5c6")
    assert "refresh_tokens" in _table_sql(db_path, "refresh_tokens")

    command.downgrade(config, "9b3d5f7a1c42")
    assert "refresh_tokens" in _table_sql(db_path, "refresh_tokens")

    command.upgrade(config, "head")
    assert "idx_refresh_hash" in _index_names(db_path, "refresh_tokens")
    assert "idx_refresh_user" in _index_names(db_path, "refresh_tokens")
