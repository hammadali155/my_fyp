from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, StrictBool


class NotificationSettingsResponse(BaseModel):
    id: int
    in_app_enabled: bool
    email_enabled: bool
    push_enabled: bool
    reminder_time: str | None

    model_config = {"from_attributes": True}


class NotificationSettingsUpdate(BaseModel):
    in_app_enabled: StrictBool | None = None
    email_enabled: StrictBool | None = None
    push_enabled: StrictBool | None = None
    reminder_time: str | None = Field(
        default=None, pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$"
    )


class NotificationResponse(BaseModel):
    id: int
    type: str
    title: str
    body: str
    data_json: dict[str, object] = Field(default_factory=dict)
    related_id: int | None
    read_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class NotificationListResponse(BaseModel):
    items: list[NotificationResponse]
    total: int
    unread_count: int
