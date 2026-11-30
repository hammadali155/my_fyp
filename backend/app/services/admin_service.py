from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.admin_audit import AdminAudit
from app.models.path import Lesson
from app.models.user import User
from app.schemas.admin import (
    AdminAuditItem,
    AdminAuditList,
    AdminLessonItem,
    AdminLessonList,
    AdminUserItem,
    AdminUserList,
)

logger = get_logger("services.admin")


class AdminService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_users(self, *, limit: int, offset: int) -> AdminUserList:
        total = (await self.db.execute(select(func.count()).select_from(User))).scalar_one()
        rows = (
            await self.db.execute(
                select(User).order_by(User.id.asc()).limit(limit).offset(offset)
            )
        ).scalars().all()
        return AdminUserList(
            total=int(total), items=[AdminUserItem.model_validate(row) for row in rows]
        )

    async def list_lessons(self, *, limit: int, offset: int) -> AdminLessonList:
        total = (await self.db.execute(select(func.count()).select_from(Lesson))).scalar_one()
        rows = (
            await self.db.execute(
                select(Lesson)
                .order_by(Lesson.level.asc(), Lesson.sequence.asc(), Lesson.id.asc())
                .limit(limit)
                .offset(offset)
            )
        ).scalars().all()
        return AdminLessonList(
            total=int(total), items=[AdminLessonItem.model_validate(row) for row in rows]
        )

    async def list_audit(self, *, limit: int, offset: int) -> AdminAuditList:
        total = (
            await self.db.execute(select(func.count()).select_from(AdminAudit))
        ).scalar_one()
        rows = (
            await self.db.execute(
                select(AdminAudit)
                .order_by(AdminAudit.created_at.desc(), AdminAudit.id.desc())
                .limit(limit)
                .offset(offset)
            )
        ).scalars().all()
        return AdminAuditList(
            total=int(total), items=[AdminAuditItem.model_validate(row) for row in rows]
        )

    async def record_audit(
        self,
        admin_id: int,
        action: str,
        target_type: str,
        target_id: int | None,
        details: dict[str, Any] | None = None,
    ) -> AdminAuditItem:
        entry = AdminAudit(
            admin_id=admin_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            details_json=details,
        )
        self.db.add(entry)
        await self.db.commit()
        await self.db.refresh(entry)
        logger.info("Admin audit admin_id=%d action=%s target=%s", admin_id, action, target_id)
        return AdminAuditItem.model_validate(entry)

    async def set_lesson_visibility(
        self, admin_id: int, lesson_id: int, visible: bool
    ) -> AdminLessonItem:
        lesson = (
            await self.db.execute(select(Lesson).where(Lesson.id == lesson_id))
        ).scalar_one_or_none()
        if lesson is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found"
            )
        previous = lesson.visible
        lesson.visible = visible
        await self.db.flush()
        await self.record_audit(
            admin_id,
            "lesson_visibility",
            "lesson",
            lesson_id,
            {"from": previous, "to": visible},
        )
        await self.db.refresh(lesson)
        return AdminLessonItem.model_validate(lesson)
