from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

DEFAULT_JWT_SECRET = "CHANGE-ME-in-production"


def escape_percent(url: str) -> str:
    """Escape a URL for Alembic's config, which treats % as a placeholder."""
    return url.replace("%", "%%")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Jawhar API"
    app_version: str = "0.1.0"
    debug: bool = False

    database_url: str = "sqlite+aiosqlite:///./jawhar.db"

    jwt_secret: str = DEFAULT_JWT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    cors_origins: Annotated[list[str], NoDecode] = ["*"]

    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_timeout_seconds: float = 20.0
    gemini_max_retries: int = 2
    gemini_retry_backoff_seconds: float = 0.5

    tutor_context_max_chars: int = 6000
    tutor_daily_message_limit: int = 40
    tutor_history_max_tokens: int = 2000
    srs_daily_new_cards_limit: int = 20
    curriculum_show_drafts: bool = False

    nahw_parser_url: str = "http://localhost:8765"
    nahw_farasa_parser_url: str = "http://localhost:8766"
    nahw_default_parser: str = "camelparser2.0"
    nahw_parser_timeout_seconds: float = 120.0

    redis_url: str = "redis://localhost:6379/0"
    cache_enabled: bool = False
    cache_key_prefix: str = "jawhar:"
    cache_ttl_seconds: int = Field(default=300, ge=1)

    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None

    log_level: str = "INFO"
    log_json: bool = False

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _read_origins(cls, value: object) -> object:
        """Accept a JSON list, a comma-separated list or a single origin."""
        if not isinstance(value, str):
            return value
        if value.strip().startswith("["):
            return json.loads(value)
        return [item.strip() for item in value.split(",") if item.strip()]

    @field_validator("database_url", mode="before")
    @classmethod
    def _trim_url(cls, value: object) -> object:
        return value.strip().strip("\"'").strip() if isinstance(value, str) else value

    @property
    def uses_default_secret(self) -> bool:
        return self.jwt_secret == DEFAULT_JWT_SECRET

    @property
    def project_root(self) -> Path:
        return Path(__file__).resolve().parent.parent.parent

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def database_url_asyncpg(self) -> str:
        """Return DATABASE_URL with the asyncpg driver and compatible SSL options.

        SQLAlchemy defaults to psycopg for bare PostgreSQL URLs, but we use
        asyncpg. Normalize 'postgres://' and 'postgresql://' to
        'postgresql+asyncpg://'. Supabase connection strings use libpq's
        'sslmode' query parameter, which asyncpg rejects; map it to 'ssl'.
        """
        url = self.database_url
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                url = f"postgresql+asyncpg://{url[len(prefix):]}"
                break
        if not url.startswith("postgresql+asyncpg://"):
            return url

        parts = urlsplit(url)
        sslmode = None
        filtered: list[tuple[str, str]] = []
        for key, value in parse_qsl(parts.query, keep_blank_values=True):
            if key == "sslmode":
                sslmode = value
            else:
                filtered.append((key, value))
        if sslmode is not None and not any(key == "ssl" for key, _ in filtered):
            filtered.append(("ssl", sslmode))
        return urlunsplit(
            (parts.scheme, parts.netloc, parts.path, urlencode(filtered), parts.fragment)
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
