from __future__ import annotations

from fastapi import APIRouter, Query

from app.core.deps import AdminUser, DbSession
from app.core.logging import get_logger
from app.schemas.admin import (
    AdminAuditList,
    AdminLessonItem,
    AdminLessonList,
    AdminUserList,
    LessonVisibilityRequest,
)
from app.services.admin_service import AdminService

router = APIRouter(prefix="/admin", tags=["Administration"])
logger = get_logger("api.admin")


@router.get(
    "/users",
    response_model=AdminUserList,
    summary="Read-only list of accounts (no credentials or tokens)",
)
async def list_users(
    admin: AdminUser,
    db: DbSession,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> AdminUserList:
    return await AdminService(db).list_users(limit=limit, offset=offset)


@router.get(
    "/content/lessons",
    response_model=AdminLessonList,
    summary="Read-only list of generated lessons and their visibility",
)
async def list_lessons(
    admin: AdminUser,
    db: DbSession,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> AdminLessonList:
    return await AdminService(db).list_lessons(limit=limit, offset=offset)


@router.get(
    "/audit",
    response_model=AdminAuditList,
    summary="Read-only administrative action log",
)
async def list_audit(
    admin: AdminUser,
    db: DbSession,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> AdminAuditList:
    return await AdminService(db).list_audit(limit=limit, offset=offset)


@router.patch(
    "/content/lessons/{lesson_id}/visibility",
    response_model=AdminLessonItem,
    summary="Set a generated lesson's visibility; no other lesson field is mutable",
)
async def set_lesson_visibility(
    lesson_id: int,
    req: LessonVisibilityRequest,
    admin: AdminUser,
    db: DbSession,
) -> AdminLessonItem:
    return await AdminService(db).set_lesson_visibility(admin.id, lesson_id, req.visible)
