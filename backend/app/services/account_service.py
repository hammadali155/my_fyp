from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import ColumnElement, Table, delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.core.security import verify_password
from app.db.base import Base
from app.models.user import User

logger = get_logger("services.account")


def owned_rows(user_id: int) -> list[tuple[Table, ColumnElement[bool]]]:
    """List every table whose rows belong to a user, with the rows to remove.

    It follows the ON DELETE CASCADE links from ``users``, so tables added later
    are included. Children come before their parents.
    """
    users = Base.metadata.tables[User.__tablename__]
    owned: dict[str, ColumnElement[bool]] = {users.name: users.c.id == user_id}
    found: list[tuple[Table, ColumnElement[bool]]] = [(users, owned[users.name])]
    for table in Base.metadata.sorted_tables:
        links = [
            key.parent.in_(select(key.column).where(owned[key.column.table.name]))
            for key in table.foreign_keys
            if key.ondelete == "CASCADE" and key.column.table.name in owned
        ]
        if links and table.name not in owned:
            owned[table.name] = or_(*links)
            found.append((table, owned[table.name]))
    return found[::-1]


class AccountService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def delete_account(self, user: User, password: str) -> None:
        """Erase a user and everything they own."""
        if user.role == "admin":
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "Admin accounts cannot be deleted from the app."
            )
        if not verify_password(password, user.password_hash):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "That password is not correct.")
        user_id = user.id
        for table, condition in owned_rows(user_id):
            await self.db.execute(delete(table).where(condition))
        await self.db.commit()
        logger.info("Deleted user_id=%d and all their data", user_id)
