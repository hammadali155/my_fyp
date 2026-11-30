from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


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


class DailyChallengeOption(BaseModel):
    id: str
    text: str


class DailyChallengeResponse(BaseModel):
    challenge_date: date
    challenge_key: str
    prompt: str
    word_id: int
    word_text: str
    verse_id: int
    surah_number: int
    ayah_number: int
    verse_text_uthmani: str
    options: list[DailyChallengeOption]
    completed: bool = False
    best_score: int | None = None


class DailyChallengeCompleteRequest(BaseModel):
    challenge_key: str = Field(min_length=1, max_length=64)
    option_id: str = Field(min_length=1, max_length=20)


class DailyChallengeCompleteResponse(BaseModel):
    challenge_date: date
    challenge_key: str
    correct: bool
    score: int
    correct_option_id: str
    xp_awarded: int
    already_completed: bool
