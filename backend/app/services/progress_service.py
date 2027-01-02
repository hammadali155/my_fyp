from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.badge import Badge, UserBadge
from app.models.challenge import DailyChallengeCompletion
from app.models.deck import LESSON_DECK_PREFIX, STARTER_DECK_NAME, Deck
from app.models.path import QuizAttempt, UserLesson
from app.models.srs import SRSCard, SRSReviewLog
from app.models.user import User
from app.models.xp_event import XPEvent
from app.schemas.progress import ProgressDay, ProgressSummaryResponse

logger = get_logger("services.progress")

XP_BY_RATING = {1: 2, 2: 5, 3: 10, 4: 15}
WEEKDAY_LABELS = ("M", "T", "W", "T", "F", "S", "S")


def utc_week_start(now: datetime | None = None) -> datetime:
    moment = now or datetime.now(UTC)
    return (moment - timedelta(days=moment.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0
    )

BADGE_CATALOG: list[dict[str, object]] = [
    {"slug": "first_review", "label": "First Review", "icon": "star", "criteria": {"type": "reviews", "value": 1}},
    {"slug": "streak_7", "label": "7-Day Streak", "icon": "flame", "criteria": {"type": "streak", "value": 7}},
    {"slug": "reviews_100", "label": "100 Reviews", "icon": "hundred", "criteria": {"type": "reviews", "value": 100}},
    {"slug": "cards_mastered_50", "label": "50 Cards Mastered", "icon": "trophy", "criteria": {"type": "mastered", "value": 50}},
    {"slug": "first_custom_deck", "label": "First Custom Deck", "icon": "layers", "criteria": {"type": "custom_deck", "value": 1}},
    {"slug": "first_lesson", "label": "First Lesson", "icon": "book", "criteria": {"type": "lessons", "value": 1}},
    {"slug": "perfect_quiz", "label": "Perfect Quiz", "icon": "target", "criteria": {"type": "perfect_quiz", "value": 1}},
    {"slug": "weekly_xp_100", "label": "100 XP in a Week", "icon": "bolt", "criteria": {"type": "weekly_xp", "value": 100}},
    {"slug": "challenge_3", "label": "Challenge Streak", "icon": "calendar", "criteria": {"type": "challenges", "value": 3}},
]


def compute_streak_update(last_review_date: date | None, current_streak: int, today: date) -> int:
    """Single source of truth for streak transitions.

    - No prior review -> streak starts at 1.
    - Same day -> unchanged.
    - Yesterday -> +1.
    - Older (missed day) -> reset to 1.
    """
    if last_review_date is None:
        return 1
    if last_review_date == today:
        return current_streak
    if last_review_date == today - timedelta(days=1):
        return current_streak + 1
    return 1


def xp_for_rating(rating: int) -> int:
    return XP_BY_RATING.get(rating, 0)


class ProgressService:
    def __init__(self, db: AsyncSession):
        self.db = db

    @staticmethod
    def _apply_activity_to_user(user: User, on: date) -> None:
        anchor = user.last_activity_date or user.last_review_date
        user.streak_days = compute_streak_update(anchor, user.streak_days, on)
        user.last_activity_date = on

    async def apply_activity(self, user_id: int, on: date) -> None:
        user = await self.db.get_one(User, user_id)
        self._apply_activity_to_user(user, on)

    def add_xp_event(
        self, user_id: int, amount: int, reason: str, related_id: int | None = None
    ) -> None:
        if amount:
            self.db.add(
                XPEvent(
                    user_id=user_id,
                    amount=amount,
                    reason=reason,
                    related_id=related_id,
                )
            )

    def award_xp(
        self, user: User, amount: int, reason: str, related_id: int | None = None
    ) -> None:
        """Add XP to the user's total and the ledger together."""
        user.xp += amount
        self.add_xp_event(user.id, amount, reason, related_id)

    async def apply_review_progress(
        self, user_id: int, rating: int, reviewed_on: date, *, review_log_id: int | None = None
    ) -> None:
        user = (await self.db.execute(select(User).where(User.id == user_id))).scalar_one()
        self._apply_activity_to_user(user, reviewed_on)
        user.last_review_date = reviewed_on
        self.award_xp(user, xp_for_rating(rating), "srs_review", review_log_id)
        await self.check_and_award_badges(user_id)

    async def recompute_user_streak(self, user_id: int) -> None:
        from app.models.path import QuizAttempt, UserLesson

        user = (await self.db.execute(select(User).where(User.id == user_id))).scalar_one()
        activity_dates: set[date] = set()

        review_rows = (
            await self.db.execute(
                select(SRSReviewLog.reviewed_at).where(
                    SRSReviewLog.user_id == user_id, SRSReviewLog.undone.is_(False)
                )
            )
        ).scalars().all()
        for value in review_rows:
            if isinstance(value, datetime):
                activity_dates.add(value.date())
            elif isinstance(value, date):
                activity_dates.add(value)
            elif value is not None:
                activity_dates.add(date.fromisoformat(str(value)[:10]))

        quiz_rows = (
            await self.db.execute(
                select(QuizAttempt.completed_at).where(
                    QuizAttempt.user_id == user_id,
                    QuizAttempt.status == "submitted",
                    QuizAttempt.completed_at.is_not(None),
                )
            )
        ).scalars().all()
        for qv in quiz_rows:
            if isinstance(qv, datetime):
                activity_dates.add(qv.date())
            elif isinstance(qv, date):
                activity_dates.add(qv)
            elif qv is not None:
                activity_dates.add(date.fromisoformat(str(qv)[:10]))

        lesson_rows = (
            await self.db.execute(
                select(UserLesson.completed_at).where(
                    UserLesson.user_id == user_id,
                    UserLesson.status == "completed",
                    UserLesson.completed_at.is_not(None),
                )
            )
        ).scalars().all()
        for lv in lesson_rows:
            if isinstance(lv, datetime):
                activity_dates.add(lv.date())
            elif isinstance(lv, date):
                activity_dates.add(lv)
            elif lv is not None:
                activity_dates.add(date.fromisoformat(str(lv)[:10]))

        challenge_dates = (
            await self.db.execute(
                select(DailyChallengeCompletion.challenge_date).where(
                    DailyChallengeCompletion.user_id == user_id
                )
            )
        ).scalars().all()
        activity_dates.update(challenge_dates)

        review_day_rows = (
            await self.db.execute(
                select(func.max(SRSReviewLog.reviewed_at)).where(
                    SRSReviewLog.user_id == user_id, SRSReviewLog.undone.is_(False)
                )
            )
        ).scalar_one_or_none()
        if isinstance(review_day_rows, datetime):
            user.last_review_date = review_day_rows.date()
        elif isinstance(review_day_rows, date):
            user.last_review_date = review_day_rows
        else:
            user.last_review_date = None

        if not activity_dates:
            user.streak_days = 0
            user.last_activity_date = None
            return

        last = max(activity_dates)
        streak = 1
        cursor = last
        while cursor - timedelta(days=1) in activity_dates:
            cursor -= timedelta(days=1)
            streak += 1
        user.streak_days = streak
        user.last_activity_date = last

    async def get_summary(self, user_id: int) -> ProgressSummaryResponse:
        user = (await self.db.execute(select(User).where(User.id == user_id))).scalar_one()
        badges = await self.get_badges(user_id)
        start = utc_week_start()
        rows = (
            await self.db.execute(
                select(XPEvent.created_at, XPEvent.amount).where(
                    XPEvent.user_id == user_id,
                    XPEvent.created_at >= start,
                )
            )
        ).all()
        daily = [0] * 7
        for created_at, amount in rows:
            moment = created_at
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=UTC)
            offset = (moment.astimezone(UTC).date() - start.date()).days
            if 0 <= offset < 7:
                daily[offset] += amount
        weekly_xp = [
            ProgressDay(
                date=start.date() + timedelta(days=index),
                label=WEEKDAY_LABELS[index],
                xp=daily[index],
            )
            for index in range(7)
        ]
        return ProgressSummaryResponse(
            level=user.level,
            xp_total=user.xp,
            xp_weekly=sum(daily),
            streak_days=user.streak_days,
            active_days=sum(1 for value in daily if value > 0),
            badges_earned=sum(1 for badge in badges if badge["earned"]),
            badges_total=len(badges),
            weekly_xp=weekly_xp,
        )

    async def get_badges(self, user_id: int) -> list[dict[str, object]]:
        await self._ensure_catalog()
        rows = (
            await self.db.execute(
                select(Badge, UserBadge)
                .outerjoin(
                    UserBadge,
                    (UserBadge.badge_id == Badge.id) & (UserBadge.user_id == user_id),
                )
                .order_by(Badge.id.asc())
            )
        ).all()
        return [
            {
                "slug": badge.slug,
                "label": badge.label,
                "icon": badge.icon,
                "criteria": badge.criteria_json,
                "earned": ub is not None,
                "earned_at": ub.earned_at if ub else None,
            }
            for badge, ub in rows
        ]

    async def check_and_award_badges(self, user_id: int) -> list[str]:
        counts = (
            await self.db.execute(
                select(
                    User.streak_days,
                    select(func.count())
                    .select_from(SRSReviewLog)
                    .where(SRSReviewLog.user_id == user_id, SRSReviewLog.undone.is_(False))
                    .scalar_subquery()
                    .label("reviews"),
                    select(func.count())
                    .select_from(SRSCard)
                    .where(SRSCard.user_id == user_id, SRSCard.state == "graduated")
                    .scalar_subquery()
                    .label("mastered"),
                    select(func.count())
                    .select_from(Deck)
                    .where(
                        Deck.user_id == user_id,
                        Deck.is_default.is_(False),
                        Deck.name != STARTER_DECK_NAME,
                        Deck.name.not_like(f"{LESSON_DECK_PREFIX}%"),
                    )
                    .scalar_subquery()
                    .label("custom_decks"),
                    select(func.count())
                    .select_from(UserLesson)
                    .where(UserLesson.user_id == user_id, UserLesson.status == "completed")
                    .scalar_subquery()
                    .label("lessons"),
                    select(func.count())
                    .select_from(QuizAttempt)
                    .where(
                        QuizAttempt.user_id == user_id,
                        QuizAttempt.status == "submitted",
                        QuizAttempt.score == QuizAttempt.total,
                    )
                    .scalar_subquery()
                    .label("perfect_quizzes"),
                    select(func.coalesce(func.sum(XPEvent.amount), 0))
                    .where(
                        XPEvent.user_id == user_id,
                        XPEvent.created_at >= utc_week_start(),
                    )
                    .scalar_subquery()
                    .label("weekly_xp"),
                    select(func.count())
                    .select_from(DailyChallengeCompletion)
                    .where(DailyChallengeCompletion.user_id == user_id)
                    .scalar_subquery()
                    .label("challenges"),
                ).where(User.id == user_id)
            )
        ).one()

        conditions = {
            "first_review": counts.reviews >= 1,
            "streak_7": counts.streak_days >= 7,
            "reviews_100": counts.reviews >= 100,
            "cards_mastered_50": counts.mastered >= 50,
            "first_custom_deck": counts.custom_decks >= 1,
            "first_lesson": counts.lessons >= 1,
            "perfect_quiz": counts.perfect_quizzes >= 1,
            "weekly_xp_100": counts.weekly_xp >= 100,
            "challenge_3": counts.challenges >= 3,
        }
        badges = await self._badge_ids(user_id)
        if not conditions.keys() <= badges.keys():
            await self._ensure_catalog()
            badges = await self._badge_ids(user_id)
        awarded: list[str] = []
        awarded_badge_ids: list[int] = []
        for slug, met in conditions.items():
            badge_id, earned = badges[slug]
            if not met or earned:
                continue
            self.db.add(UserBadge(user_id=user_id, badge_id=badge_id))
            awarded.append(slug)
            awarded_badge_ids.append(badge_id)
            logger.info("Awarded badge %s to user_id=%d", slug, user_id)
        if awarded_badge_ids:
            from app.services.notification_service import NotificationService

            notifications = NotificationService(self.db)
            for badge_id in awarded_badge_ids:
                await notifications.queue_badge_notification(user_id, badge_id)
        return awarded

    async def _badge_ids(self, user_id: int) -> dict[str, tuple[int, bool]]:
        """Map each badge slug to its id and whether the user already has it."""
        rows = (
            await self.db.execute(
                select(Badge.slug, Badge.id, UserBadge.id).outerjoin(
                    UserBadge,
                    (UserBadge.badge_id == Badge.id) & (UserBadge.user_id == user_id),
                )
            )
        ).all()
        return {slug: (badge_id, earned is not None) for slug, badge_id, earned in rows}

    async def _ensure_catalog(self) -> None:
        existing = {slug for (slug,) in (await self.db.execute(select(Badge.slug))).all()}
        for entry in BADGE_CATALOG:
            if entry["slug"] not in existing:
                self.db.add(Badge(slug=entry["slug"], label=entry["label"], icon=entry["icon"], criteria_json=entry["criteria"]))
        await self.db.flush()
