from __future__ import annotations

from fastapi import APIRouter, Query

from app.core.deps import CurrentUser, DbSession
from app.core.logging import get_logger
from app.schemas.notification import (
    NotificationListResponse,
    NotificationResponse,
    NotificationSettingsResponse,
    NotificationSettingsUpdate,
)
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications"])
logger = get_logger("api.notifications")


@router.get(
    "/settings",
    response_model=NotificationSettingsResponse,
    summary="Get the authenticated user's notification preferences",
)
async def get_settings(
    db: DbSession,
    current_user: CurrentUser,
) -> NotificationSettingsResponse:
    return await NotificationService(db).get_settings(current_user.id)


@router.patch(
    "/settings",
    response_model=NotificationSettingsResponse,
    summary="Update the authenticated user's notification preferences",
)
async def update_settings(
    req: NotificationSettingsUpdate,
    db: DbSession,
    current_user: CurrentUser,
) -> NotificationSettingsResponse:
    return await NotificationService(db).update_settings(current_user.id, req)


@router.get(
    "",
    response_model=NotificationListResponse,
    summary="List the authenticated user's in-app notifications, newest first",
)
async def list_notifications(
    db: DbSession,
    current_user: CurrentUser,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> NotificationListResponse:
    return await NotificationService(db).list_notifications(
        current_user.id, limit=limit, offset=offset
    )


@router.post(
    "/{notification_id}/read",
    response_model=NotificationResponse,
    summary="Mark one of the authenticated user's notifications as read",
)
async def mark_read(
    notification_id: int,
    db: DbSession,
    current_user: CurrentUser,
) -> NotificationResponse:
    return await NotificationService(db).mark_read(current_user.id, notification_id)


@router.delete(
    "/{notification_id}",
    status_code=204,
    summary="Delete one of the authenticated user's notifications",
)
async def delete_notification(
    notification_id: int,
    db: DbSession,
    current_user: CurrentUser,
) -> None:
    await NotificationService(db).delete_notification(current_user.id, notification_id)
