from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel


class BadgeItem(BaseModel):
    slug: str
    label: str
    icon: str | None = None
    criteria: dict[str, object]
    earned: bool
    earned_at: datetime | None = None


class BadgeListResponse(BaseModel):
    items: list[BadgeItem]
    total: int
    earned_count: int


class ProgressDay(BaseModel):
    date: date
    label: str
    xp: int


class ProgressSummaryResponse(BaseModel):
    level: str
    xp_total: int
    xp_weekly: int
    streak_days: int
    active_days: int
    badges_earned: int
    badges_total: int
    weekly_xp: list[ProgressDay]


class LeaderboardEntry(BaseModel):
    rank: int
    user_id: int
    name: str
    xp: int
    is_current_user: bool


class LeaderboardResponse(BaseModel):
    period: str
    week_start: date | None = None
    entries: list[LeaderboardEntry]
    current_user: LeaderboardEntry | None = None
