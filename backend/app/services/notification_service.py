from __future__ import annotations

from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.badge import Badge
from app.models.notification import Notification, NotificationSettings
from app.schemas.notification import (
    NotificationListResponse,
    NotificationResponse,
    NotificationSettingsResponse,
    NotificationSettingsUpdate,
)

logger = get_logger("services.notification")


class NotificationService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def _get_or_create_settings(self, user_id: int) -> NotificationSettings:
        settings = (
            await self.db.execute(
                select(NotificationSettings).where(NotificationSettings.user_id == user_id)
            )
        ).scalar_one_or_none()
        if settings is None:
            settings = NotificationSettings(user_id=user_id)
            self.db.add(settings)
            await self.db.commit()
            await self.db.refresh(settings)
        return settings

    async def get_settings(self, user_id: int) -> NotificationSettingsResponse:
        settings = await self._get_or_create_settings(user_id)
        return NotificationSettingsResponse.model_validate(settings)

    async def update_settings(
        self, user_id: int, req: NotificationSettingsUpdate
    ) -> NotificationSettingsResponse:
        settings = await self._get_or_create_settings(user_id)
        for field in (
            "in_app_enabled",
            "email_enabled",
            "push_enabled",
            "reminder_time",
        ):
            if field in req.model_fields_set:
                setattr(settings, field, getattr(req, field))
        await self.db.commit()
        await self.db.refresh(settings)
        return NotificationSettingsResponse.model_validate(settings)

    async def list_notifications(
        self, user_id: int, *, limit: int = 50, offset: int = 0
    ) -> NotificationListResponse:
        total = (
            await self.db.execute(
                select(func.count())
                .select_from(Notification)
                .where(Notification.user_id == user_id)
            )
        ).scalar_one()
        unread_count = (
            await self.db.execute(
                select(func.count())
                .select_from(Notification)
                .where(
                    Notification.user_id == user_id,
                    Notification.read_at.is_(None),
                )
            )
        ).scalar_one()
        rows = (
            await self.db.execute(
                select(Notification)
                .where(Notification.user_id == user_id)
                .order_by(Notification.created_at.desc(), Notification.id.desc())
                .limit(limit)
                .offset(offset)
            )
        ).scalars().all()
        return NotificationListResponse(
            items=[NotificationResponse.model_validate(row) for row in rows],
            total=total,
            unread_count=unread_count,
        )

    async def _get_owned(self, user_id: int, notification_id: int) -> Notification:
        notification = (
            await self.db.execute(
                select(Notification).where(
                    Notification.id == notification_id,
                    Notification.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if notification is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Notification not found",
            )
        return notification

    async def mark_read(
        self, user_id: int, notification_id: int
    ) -> NotificationResponse:
        notification = await self._get_owned(user_id, notification_id)
        if notification.read_at is None:
            notification.read_at = datetime.now(UTC)
            await self.db.commit()
            await self.db.refresh(notification)
        return NotificationResponse.model_validate(notification)

    async def delete_notification(self, user_id: int, notification_id: int) -> None:
        notification = await self._get_owned(user_id, notification_id)
        await self.db.delete(notification)
        await self.db.commit()

    async def queue_badge_notification(self, user_id: int, badge_id: int) -> None:
        settings = (
            await self.db.execute(
                select(NotificationSettings).where(NotificationSettings.user_id == user_id)
            )
        ).scalar_one_or_none()
        if settings is not None and not settings.in_app_enabled:
            return
        badge = (
            await self.db.execute(select(Badge).where(Badge.id == badge_id))
        ).scalar_one_or_none()
        if badge is None:
            logger.warning("Badge id=%d not found for notification", badge_id)
            return
        existing = (
            await self.db.execute(
                select(Notification.id).where(
                    Notification.user_id == user_id,
                    Notification.type == "badge_earned",
                    Notification.related_id == badge_id,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return
        self.db.add(
            Notification(
                user_id=user_id,
                type="badge_earned",
                title="Badge unlocked",
                body=f"You earned the {badge.label} badge.",
                data_json={"badge_id": badge_id, "badge_slug": badge.slug},
                related_id=badge_id,
            )
        )
        logger.info("Queued badge notification user_id=%d badge_id=%d", user_id, badge_id)

    async def notify_badge_earned(
        self, user_id: int, badge_id: int
    ) -> NotificationResponse | None:
        settings = await self._get_or_create_settings(user_id)
        if not settings.in_app_enabled:
            return None
        badge = (
            await self.db.execute(select(Badge).where(Badge.id == badge_id))
        ).scalar_one_or_none()
        if badge is None:
            logger.warning("Badge id=%d not found for notification", badge_id)
            return None
        existing = (
            await self.db.execute(
                select(Notification).where(
                    Notification.user_id == user_id,
                    Notification.type == "badge_earned",
                    Notification.related_id == badge_id,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return NotificationResponse.model_validate(existing)
        notification = Notification(
            user_id=user_id,
            type="badge_earned",
            title="Badge unlocked",
            body=f"You earned the {badge.label} badge.",
            data_json={"badge_id": badge_id, "badge_slug": badge.slug},
            related_id=badge_id,
        )
        self.db.add(notification)
        await self.db.commit()
        await self.db.refresh(notification)
        logger.info("Created badge notification user_id=%d badge_id=%d", user_id, badge_id)
        return NotificationResponse.model_validate(notification)
