from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AdminUserItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    role: str
    level: str
    is_active: bool
    xp: int
    streak_days: int
    last_activity_date: date | None = None
    created_at: datetime


class AdminUserList(BaseModel):
    items: list[AdminUserItem]
    total: int


class AdminLessonItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    module: str
    level: str
    sequence: int
    root: str | None = None
    visible: bool


class AdminLessonList(BaseModel):
    items: list[AdminLessonItem]
    total: int


class AdminAuditItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    admin_id: int
    action: str
    target_type: str
    target_id: int | None = None
    details_json: dict[str, Any] | None = None
    created_at: datetime


class AdminAuditList(BaseModel):
    items: list[AdminAuditItem]
    total: int


class LessonVisibilityRequest(BaseModel):
    visible: bool = Field(strict=True)
