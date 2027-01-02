from __future__ import annotations

from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased, defer

from app.core.logging import get_logger
from app.models.path import (
    Lesson,
    LessonPrerequisite,
    LessonWord,
    QuizAnswer,
    QuizAttempt,
    UserLesson,
)
from app.models.quran import Word
from app.models.srs import SRSCard
from app.models.user import User
from app.schemas.path import (
    LessonCard,
    LessonCompleteResponse,
    LessonDetailResponse,
    LessonListResponse,
    LessonStatus,
    ModuleProgress,
    PathCounts,
    PathNextItem,
    PathPlanResponse,
    PathProgressCounts,
    PathProgressResponse,
    RecentQuiz,
)
from app.services.frequency_service import PLACEHOLDER_ROOT
from app.services.progress_service import ProgressService
from app.services.srs_service import SRSService

logger = get_logger("services.path")

LESSON_COMPLETE_XP = 20
QUIZ_PASS_CORRECT = 4

STATUS_COMPLETED: LessonStatus = "completed"
STATUS_IN_PROGRESS: LessonStatus = "in_progress"
STATUS_AVAILABLE: LessonStatus = "available"
STATUS_LOCKED: LessonStatus = "locked"

UNLOCKED = (STATUS_AVAILABLE, STATUS_IN_PROGRESS)
LEVELS = ("beginner", "intermediate", "advanced")


def reached_levels(user: User) -> list[str]:
    return list(LEVELS[: LEVELS.index(user.level) + 1])


class PathService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _band_lessons(self, level: str) -> list[Lesson]:
        rows = (
            await self.db.execute(
                select(Lesson)
                .options(defer(Lesson.content_json))
                .where(Lesson.level == level, Lesson.visible.is_(True))
                .order_by(Lesson.sequence.asc(), Lesson.id.asc())
            )
        ).scalars().all()
        return list(rows)

    async def _user_lessons(self, user_id: int) -> dict[int, UserLesson]:
        rows = (
            await self.db.execute(
                select(UserLesson).where(UserLesson.user_id == user_id)
            )
        ).scalars().all()
        return {row.lesson_id: row for row in rows}

    async def _prerequisites(self, lesson_ids: list[int]) -> dict[int, list[int]]:
        """Return the visible same-band prerequisites of each lesson.

        Placement into a band stands in for the bands below it, so links that
        cross bands never lock a lesson. A hidden prerequisite is replaced by
        its own prerequisites, because learners cannot complete it.
        """
        required = aliased(Lesson)
        links: dict[int, list[tuple[int, bool]]] = {}
        pending = set(lesson_ids)
        while pending:
            rows = (
                await self.db.execute(
                    select(
                        LessonPrerequisite.lesson_id,
                        LessonPrerequisite.requires_lesson_id,
                        required.visible,
                    )
                    .join(Lesson, Lesson.id == LessonPrerequisite.lesson_id)
                    .join(required, required.id == LessonPrerequisite.requires_lesson_id)
                    .where(
                        LessonPrerequisite.lesson_id.in_(pending),
                        required.level == Lesson.level,
                    )
                )
            ).all()
            links.update({lesson_id: [] for lesson_id in pending})
            for lesson_id, requires_id, visible in rows:
                links[lesson_id].append((requires_id, visible))
            pending = {
                requires_id for _, requires_id, visible in rows if not visible
            } - links.keys()

        out: dict[int, list[int]] = {}
        for lesson_id in lesson_ids:
            found: list[int] = []
            seen: set[int] = set()
            stack = list(links[lesson_id])
            while stack:
                requires_id, visible = stack.pop()
                if requires_id in seen:
                    continue
                seen.add(requires_id)
                if visible:
                    found.append(requires_id)
                else:
                    stack.extend(links[requires_id])
            out[lesson_id] = found
        return out

    async def _statuses(
        self, lessons: list[Lesson], user: User
    ) -> tuple[dict[int, LessonStatus], dict[int, UserLesson]]:
        """Derive each lesson's state; lessons below the learner's level never lock."""
        user_lessons = await self._user_lessons(user.id)
        completed = {
            lesson_id
            for lesson_id, row in user_lessons.items()
            if row.status == STATUS_COMPLETED
        }
        prerequisites = await self._prerequisites(
            [lesson.id for lesson in lessons if lesson.level == user.level]
        )

        statuses: dict[int, LessonStatus] = {}
        for lesson in lessons:
            row = user_lessons.get(lesson.id)
            if lesson.id in completed:
                statuses[lesson.id] = STATUS_COMPLETED
                continue
            requires = prerequisites.get(lesson.id, [])
            if all(required in completed for required in requires):
                statuses[lesson.id] = (
                    STATUS_IN_PROGRESS
                    if row is not None and row.status == STATUS_IN_PROGRESS
                    else STATUS_AVAILABLE
                )
            else:
                statuses[lesson.id] = STATUS_LOCKED
        return statuses, user_lessons

    async def _correct_word_ids(self, user_id: int) -> set[int]:
        rows = (
            await self.db.execute(
                select(QuizAnswer.question_index, QuizAttempt.answer_key_json)
                .join(QuizAttempt, QuizAnswer.attempt_id == QuizAttempt.id)
                .where(
                    QuizAttempt.user_id == user_id,
                    QuizAttempt.kind == "lesson",
                    QuizAttempt.status == "submitted",
                    QuizAnswer.is_correct.is_(True),
                )
            )
        ).all()
        word_ids: set[int] = set()
        for index, key in rows:
            for item in key:
                if int(item.get("index", -1)) != int(index):
                    continue
                word_id = item.get("word_id")
                if word_id is not None:
                    word_ids.add(int(word_id))
        return word_ids

    async def _studied_word_ids(self, user_id: int) -> set[int]:
        rows = (
            await self.db.execute(
                select(SRSCard.word_id).where(
                    SRSCard.user_id == user_id,
                    SRSCard.word_id.is_not(None),
                )
            )
        ).scalars().all()
        return {int(word_id) for word_id in rows if word_id is not None}

    async def _next_items(
        self, user: User, cards: list[LessonCard]
    ) -> list[PathNextItem]:
        candidates = [card for card in cards if card.status in UNLOCKED]
        if not candidates:
            return []
        excluded = await self._correct_word_ids(user.id)
        excluded.update(await self._studied_word_ids(user.id))
        rows = (
            await self.db.execute(
                select(Lesson, LessonWord, Word)
                .join(Lesson, LessonWord.lesson_id == Lesson.id)
                .join(Word, LessonWord.word_id == Word.id)
                .options(defer(Lesson.content_json))
                .where(
                    Lesson.id.in_([card.id for card in candidates]),
                )
                .order_by(
                    Lesson.sequence.asc(),
                    Lesson.id.asc(),
                    LessonWord.sort_order.asc(),
                    Word.id.asc(),
                )
            )
        ).all()
        return [
            PathNextItem(
                lesson_id=lesson.id,
                lesson_title=lesson.title,
                word_id=word.id,
                text_uthmani=word.text_uthmani,
                root=word.root,
                kind=link.kind,
            )
            for lesson, link, word in rows
            if word.id not in excluded
        ]

    async def _learned_counts(self, word_ids: set[int]) -> tuple[int, int]:
        if not word_ids:
            return 0, 0
        roots = (
            await self.db.execute(
                select(Word.root).where(
                    Word.id.in_(word_ids),
                    Word.root.is_not(None),
                    Word.root != PLACEHOLDER_ROOT,
                )
            )
        ).scalars().all()
        return len(word_ids), len(set(roots))

    @staticmethod
    def _card(
        lesson: Lesson,
        status_value: LessonStatus,
        user_lessons: dict[int, UserLesson],
    ) -> LessonCard:
        row = user_lessons.get(lesson.id)
        return LessonCard(
            id=lesson.id,
            title=lesson.title,
            module=lesson.module,
            level=lesson.level,
            sequence=lesson.sequence,
            root=lesson.root,
            status=status_value,
            score=row.score if row is not None else None,
            est_minutes=lesson.est_minutes,
        )

    async def get_plan(self, user: User, level: str | None = None) -> PathPlanResponse:
        level = level or user.level
        if level not in reached_levels(user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Finish your current level to open this one",
            )
        lessons = await self._band_lessons(level)
        statuses, user_lessons = await self._statuses(lessons, user)
        cards = [
            self._card(lesson, statuses[lesson.id], user_lessons)
            for lesson in lessons
        ]
        counts = PathCounts(
            total=len(cards),
            completed=sum(1 for card in cards if card.status == STATUS_COMPLETED),
            available=sum(1 for card in cards if card.status in UNLOCKED),
            locked=sum(1 for card in cards if card.status == STATUS_LOCKED),
        )
        next_lesson_id = next(
            (card.id for card in cards if card.status in UNLOCKED), None
        )
        return PathPlanResponse(
            level=level,
            levels=reached_levels(user),
            lessons=cards,
            counts=counts,
            next_lesson_id=next_lesson_id,
            next_items=await self._next_items(user, cards),
        )

    async def get_progress(self, user: User) -> PathProgressResponse:
        plan = await self.get_plan(user)
        cards = plan.lessons
        total = len(cards)
        completed = plan.counts.completed
        counts = PathProgressCounts(
            total=total,
            completed=completed,
            available=plan.counts.available,
            locked=plan.counts.locked,
            percent=round(completed * 100 / total, 1) if total else 0.0,
        )

        modules_by_name: dict[str, ModuleProgress] = {}
        for card in cards:
            module = modules_by_name.get(card.module)
            if module is None:
                module = ModuleProgress(module=card.module, total=0, completed=0)
                modules_by_name[card.module] = module
            module.total += 1
            if card.status == STATUS_COMPLETED:
                module.completed += 1

        attempts = (
            await self.db.execute(
                select(QuizAttempt)
                .where(
                    QuizAttempt.user_id == user.id,
                    QuizAttempt.kind == "lesson",
                    QuizAttempt.status == "submitted",
                )
                .order_by(QuizAttempt.completed_at.asc(), QuizAttempt.id.asc())
            )
        ).scalars().all()
        score_points = [
            RecentQuiz(
                attempt_id=attempt.id,
                lesson_id=attempt.lesson_id,
                score=attempt.score or 0,
                total=attempt.total,
                passed=(attempt.score or 0) >= QUIZ_PASS_CORRECT,
                completed_at=attempt.completed_at,
            )
            for attempt in attempts
        ]
        correct_word_ids = await self._correct_word_ids(user.id)
        words_learned, roots_learned = await self._learned_counts(correct_word_ids)
        srs = await SRSService(self.db).get_stats(user.id)

        return PathProgressResponse(
            level=user.level,
            counts=counts,
            modules=list(modules_by_name.values()),
            xp=user.xp,
            streak_days=srs.streak_days,
            last_activity_date=user.last_activity_date,
            next_lesson=next((card for card in cards if card.status in UNLOCKED), None),
            recent_quizzes=list(reversed(score_points))[:10],
            words_learned=words_learned,
            roots_learned=roots_learned,
            quiz_scores_over_time=score_points,
            srs=srs,
        )

    async def list_lessons(
        self,
        user: User,
        *,
        module: str | None = None,
        status_value: LessonStatus | None = None,
    ) -> LessonListResponse:
        lessons = await self._band_lessons(user.level)
        if module is not None:
            lessons = [lesson for lesson in lessons if lesson.module == module]
        statuses, user_lessons = await self._statuses(lessons, user)
        cards = [
            self._card(lesson, statuses[lesson.id], user_lessons)
            for lesson in lessons
        ]
        if status_value is not None:
            cards = [card for card in cards if card.status == status_value]
        return LessonListResponse(lessons=cards, total=len(cards))

    async def lesson_status(self, user: User, lesson: Lesson) -> LessonStatus:
        statuses, _ = await self._statuses([lesson], user)
        return statuses[lesson.id]

    async def _passed_quiz(self, user_id: int, lesson_id: int) -> bool:
        return (
            await self.db.execute(
                select(QuizAttempt.id)
                .where(
                    QuizAttempt.user_id == user_id,
                    QuizAttempt.lesson_id == lesson_id,
                    QuizAttempt.kind == "lesson",
                    QuizAttempt.status == "submitted",
                    QuizAttempt.score >= QUIZ_PASS_CORRECT,
                )
                .limit(1)
            )
        ).scalar_one_or_none() is not None

    async def _advance(
        self,
        user: User,
        lesson: Lesson,
        lessons: list[Lesson],
        statuses: dict[int, LessonStatus],
    ) -> tuple[bool, int | None]:
        """Return whether the learner moved up a level, and their next lesson."""
        place = lessons.index(lesson)
        waiting = [
            item.id
            for item in (*lessons[place + 1 :], *lessons[:place])
            if statuses[item.id] in UNLOCKED
        ]
        if waiting:
            return False, waiting[0]
        if any(value != STATUS_COMPLETED for value in statuses.values()):
            return False, None
        current = LEVELS.index(user.level)
        start = current if lesson.level != user.level else current + 1
        for level in LEVELS[start:]:
            higher = await self._band_lessons(level)
            if not higher:
                continue
            level_up = level != user.level
            user.level = level
            found, _ = await self._statuses(higher, user)
            return level_up, next(
                (item.id for item in higher if found[item.id] in UNLOCKED), None
            )
        return False, None

    async def complete_lesson(
        self, user: User, lesson_id: int, *, require_quiz: bool = True
    ) -> LessonCompleteResponse:
        now = datetime.now(UTC)
        level = (
            await self.db.execute(
                select(Lesson.level).where(
                    Lesson.id == lesson_id, Lesson.level.in_(reached_levels(user))
                )
            )
        ).scalar_one_or_none()
        lessons = await self._band_lessons(level) if level else []
        lesson = next((item for item in lessons if item.id == lesson_id), None)
        if lesson is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lesson not found in your learning path",
            )

        before, user_lessons = await self._statuses(lessons, user)
        row = user_lessons.get(lesson.id)
        current = before[lesson.id]

        if current == STATUS_LOCKED:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Lesson is locked; complete its prerequisites first",
            )
        xp_awarded = 0
        after = before
        if current != STATUS_COMPLETED:
            if require_quiz and not await self._passed_quiz(user.id, lesson.id):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Pass the quiz first: answer at least {QUIZ_PASS_CORRECT} of 5",
                )
            if row is None:
                row = UserLesson(user_id=user.id, lesson_id=lesson.id)
                self.db.add(row)
            row.status = STATUS_COMPLETED
            row.completed_at = now
            xp_awarded = LESSON_COMPLETE_XP
            progress = ProgressService(self.db)
            progress.award_xp(user, xp_awarded, "lesson", lesson.id)
            await progress.apply_activity(user.id, now.date())
            await self.db.flush()
            await progress.check_and_award_badges(user.id)
            after, _ = await self._statuses(lessons, user)

        level_up, next_lesson_id = await self._advance(user, lesson, lessons, after)
        await self.db.commit()
        logger.info(
            "user_id=%d completed lesson_id=%d, xp=%d, level=%s",
            user.id,
            lesson.id,
            user.xp,
            user.level,
        )
        return LessonCompleteResponse(
            lesson_id=lesson.id,
            status=STATUS_COMPLETED,
            score=row.score if row is not None else None,
            unlocked=[
                item.id
                for item in lessons
                if before[item.id] == STATUS_LOCKED and after[item.id] != STATUS_LOCKED
            ],
            xp_awarded=xp_awarded,
            streak_days=user.streak_days,
            level=user.level,
            level_up=level_up,
            next_lesson_id=next_lesson_id,
        )

    async def get_lesson(self, user: User, lesson_id: int) -> LessonDetailResponse:
        lesson = (
            await self.db.execute(select(Lesson).where(Lesson.id == lesson_id))
        ).scalar_one_or_none()
        if lesson is None or not lesson.visible or lesson.level not in reached_levels(user):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lesson not found in your learning path",
            )

        statuses, _ = await self._statuses([lesson], user)
        lesson_status = statuses[lesson.id]
        if lesson_status == STATUS_LOCKED:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Lesson is locked; complete its prerequisites first",
            )

        return LessonDetailResponse(
            id=lesson.id,
            title=lesson.title,
            module=lesson.module,
            level=lesson.level,
            sequence=lesson.sequence,
            root=lesson.root,
            est_minutes=lesson.est_minutes,
            content=lesson.content_json,
            status=lesson_status,
        )
