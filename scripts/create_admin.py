#!/usr/bin/env python3
"""Create an administrator account by explicit CLI bootstrap.

Registration never accepts a role; the only way to grant admin is this script,
run against a local or SQLite database with an existing migrated schema.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.session import async_session_factory  # noqa: E402
from app.models.user import User  # noqa: E402


class UnsafeDatabaseError(RuntimeError):
    pass


class AdminExistsError(RuntimeError):
    pass


def assert_safe_database_url(url: str) -> None:
    lowered = url.lower()
    if "prod" in lowered:
        raise UnsafeDatabaseError(
            f"Refusing to create an admin in a production-looking database: {url}"
        )
    if lowered.startswith("sqlite"):
        return
    host = urlsplit(url).hostname
    if host in {None, "", "localhost", "127.0.0.1", "::1", "0.0.0.0"}:
        return
    raise UnsafeDatabaseError(f"Refusing to create an admin in a remote database: {url}")


async def create_admin_account(
    db: AsyncSession,
    email: str,
    password: str,
    *,
    name: str = "Administrator",
    promote: bool = False,
) -> User:
    normalized = email.strip().lower()
    if not normalized or len(password) < 8:
        raise ValueError("A valid email and a password of at least 8 characters are required")
    result = await db.execute(select(User).where(User.email == normalized))
    user = result.scalar_one_or_none()
    if user is None:
        user = User(
            email=normalized,
            name=name,
            password_hash=hash_password(password),
            role="admin",
        )
        db.add(user)
    else:
        if not promote:
            raise AdminExistsError(
                f"{normalized} already exists; rerun with --promote to grant admin explicitly"
            )
        user.role = "admin"
        user.is_active = True
    await db.commit()
    await db.refresh(user)
    return user


async def _run(args: argparse.Namespace) -> None:
    settings = get_settings()
    assert_safe_database_url(settings.database_url)
    password = args.password or getpass.getpass("New admin password: ")
    async with async_session_factory() as db:
        user = await create_admin_account(
            db,
            args.email,
            password,
            name=args.name,
            promote=args.promote,
        )
    print(f"Admin ready: {user.email} (id={user.id}, role={user.role})")


def main() -> None:
    parser = argparse.ArgumentParser(description="Bootstrap a Jawhar administrator account")
    parser.add_argument("--email", required=True, help="Admin email address")
    parser.add_argument("--name", default="Administrator", help="Display name")
    parser.add_argument("--password", help="Omit to enter the password without echo")
    parser.add_argument(
        "--promote",
        action="store_true",
        help="Explicitly grant admin to an existing account",
    )
    args = parser.parse_args()
    try:
        asyncio.run(_run(args))
    except (UnsafeDatabaseError, AdminExistsError, ValueError) as err:
        print(f"Error: {err}", file=sys.stderr)
        raise SystemExit(1) from err


if __name__ == "__main__":
    main()
