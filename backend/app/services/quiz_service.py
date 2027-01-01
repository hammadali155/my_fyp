from __future__ import annotations

import random
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.pos_labels import pos_label
from app.models.deck import LESSON_DECK_PREFIX, Deck
from app.models.path import (
    AssessmentAttempt,
    Lesson,
    QuizAnswer,
    QuizAttempt,
    UserLesson,
)
from app.models.quran import Surah, Verse, Word
from app.models.srs import SRSCard
from app.models.user import User
from app.schemas.path import (
    AssessmentResultResponse,
    AssessmentSkill,
    QuizOption,
    QuizQuestion,
    QuizResultItem,
    QuizStartResponse,
    QuizSubmitResponse,
    QuizType,
    QuizVerse,
    QuizVerseWord,
)
from app.schemas.srs import SRSCardCreate
from app.services.path_service import (
    LEVELS,
    QUIZ_PASS_CORRECT,
    STATUS_COMPLETED,
    STATUS_IN_PROGRESS,
    STATUS_LOCKED,
    PathService,
    reached_levels,
)
from app.services.progress_service import ProgressService
from app.services.srs_service import SRSService
from app.services.vocabulary_quiz import (
    GAP,
    Entry,
    VocabularyQuestion,
    VocabularyQuizError,
    build_placement,
    build_quiz,
    lesson_entries,
)

logger = get_logger("services.quiz")

NEARBY_LESSONS = 12
XP_PER_CORRECT = 2

ASSESSMENT_SEED = 20_261_122
PLACEMENT_QUESTIONS = (("beginner", 8), ("intermediate", 7), ("advanced", 5))

BEGINNER_MAX_SCORE = 7
INTERMEDIATE_MAX_SCORE = 14

ITEM_TYPE_BY_QUIZ: dict[QuizType, str] = {
    "root": "root",
    "meaning": "vocabulary",
    "fill_blank": "verse_fill_blank",
    "pos": "grammar_rule",
    "word": "vocabulary",
    "root_family": "root",
}


def placement_for_score(score: int) -> str:
    if score > INTERMEDIATE_MAX_SCORE:
        return "advanced"
    if score > BEGINNER_MAX_SCORE:
        return "intermediate"
    return "beginner"


class QuizService:
    def __init__(self, db: AsyncSession):
        self.db = db

    @staticmethod
    def _vocabulary_question(item: VocabularyQuestion, index: int) -> QuizQuestion:
        verse = None
        position = None
        gap_text = None
        if item.example is not None:
            words = item.example["words"]
            position = next(
                place
                for place, word in enumerate(words, start=1)
                if word["word_id"] == item.example["word_id"]
            )
            verse = QuizVerse(
                surah_number=item.example["surah_number"],
                ayah_number=item.example["ayah_number"],
                translation_en=item.example["translation_en"] if item.hides_word else None,
                words=[
                    QuizVerseWord(word_id=None, text_uthmani=None)
                    if item.hides_word and place == position
                    else QuizVerseWord(**word)
                    for place, word in enumerate(words, start=1)
                ],
            )
            gap_text = " ".join(word.text_uthmani or GAP for word in verse.words)
        return QuizQuestion(
            index=index,
            type=item.type,
            prompt=item.prompt,
            options=[QuizOption(id=text, text=text) for text in item.options],
            word=None,
            word_id=item.word_id if item.type == "meaning" else None,
            verse_id=item.example["verse_id"] if item.example else None,
            verse_text_uthmani=gap_text if item.hides_word else None,
            hidden_position=position if item.hides_word else None,
            verse=verse,
            highlight_word_id=item.word_id if item.type == "meaning" else None,
        )

    async def _nearby_entries(self, lesson: Lesson) -> tuple[list[Entry], list[Entry]]:
        """Return words of the lessons just before and after this one."""
        level_rank = case({"beginner": 0, "intermediate": 1}, value=Lesson.level, else_=2)
        ids = list(
            (
                await self.db.execute(
                    select(Lesson.id)
                    .where(Lesson.module == lesson.module, Lesson.visible.is_(True))
                    .order_by(level_rank, Lesson.sequence)
                )
            ).scalars()
        )
        place = ids.index(lesson.id) if lesson.id in ids else 0
        start = max(0, min(place - NEARBY_LESSONS, len(ids) - 2 * NEARBY_LESSONS - 1))
        window = ids[start : start + 2 * NEARBY_LESSONS + 1]
        rows = (
            await self.db.execute(
                select(Lesson.id, Lesson.root, Lesson.content_json["forms"]).where(
                    Lesson.id.in_(window)
                )
            )
        ).all()
        found = {
            lesson_id: lesson_entries({"root": root, "forms": forms or []})
            for lesson_id, root, forms in rows
        }
        earlier = [e for i in window if ids.index(i) < place for e in found.get(i, [])]
        later = [e for i in window if ids.index(i) > place for e in found.get(i, [])]
        return earlier, later

    async def build_lesson_questions(
        self, lesson: Lesson, *, seed: int
    ) -> tuple[list[QuizQuestion], list[dict[str, Any]]]:
        if not lesson.content_json.get("words"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This lesson needs refreshing; run scripts/seed_lessons.py",
            )
        earlier, later = await self._nearby_entries(lesson)
        try:
            built = build_quiz(lesson.content_json, earlier, later, random.Random(seed))
        except VocabularyQuizError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail=str(exc)
            ) from exc
        return self._questions_and_key(built)

    def _questions_and_key(
        self, built: Sequence[VocabularyQuestion]
    ) -> tuple[list[QuizQuestion], list[dict[str, Any]]]:
        questions = [
            self._vocabulary_question(item, index) for index, item in enumerate(built, start=1)
        ]
        key = [
            {
                "index": index,
                "item_type": item.type,
                "correct_option_id": item.answer,
                "explanation": item.explanation,
                "word_id": item.word_id,
                "verse_id": item.example["verse_id"] if item.example else None,
                "gloss": item.gloss,
            }
            for index, item in enumerate(built, start=1)
        ]
        return questions, key

    async def _placement_lessons(self, level: str, count: int) -> list[dict[str, Any]]:
        """Return the content of lessons spread evenly across a level."""
        ids = (
            await self.db.execute(
                select(Lesson.id)
                .where(
                    Lesson.module == "vocabulary",
                    Lesson.level == level,
                    Lesson.visible.is_(True),
                )
                .order_by(Lesson.sequence)
            )
        ).scalars().all()
        if len(ids) > count:
            step = (len(ids) - 1) / (count - 1)
            ids = [ids[round(index * step)] for index in range(count)]
        contents = {
            lesson_id: content
            for lesson_id, content in (
                await self.db.execute(
                    select(Lesson.id, Lesson.content_json).where(Lesson.id.in_(ids))
                )
            ).all()
        }
        return [contents[lesson_id] for lesson_id in ids if contents[lesson_id].get("words")]

    async def build_assessment(
        self,
    ) -> tuple[list[QuizQuestion], list[dict[str, Any]]]:
        bands = [
            (await self._placement_lessons(level, count), count)
            for level, count in PLACEMENT_QUESTIONS
        ]
        try:
            return self._questions_and_key(
                build_placement(bands, random.Random(ASSESSMENT_SEED))
            )
        except VocabularyQuizError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail=str(exc)
            ) from exc

    def _validate_answers(
        self,
        answers: list[Any],
        key_by_index: dict[int, dict[str, Any]],
        options_by_index: dict[int, set[str]],
    ) -> dict[int, str]:
        chosen: dict[int, str] = {}
        for answer in answers:
            index = int(answer.index)
            if index in chosen:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Duplicate answer for question {index}",
                )
            if index not in key_by_index:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Unknown question index {index}",
                )
            if answer.option_id not in options_by_index[index]:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"Unknown option for question {index}",
                )
            chosen[index] = answer.option_id
        return chosen

    @staticmethod
    def _results(
        key_items: list[dict[str, Any]], chosen: dict[int, str]
    ) -> list[QuizResultItem]:
        return [
            QuizResultItem(
                index=int(item["index"]),
                question_type=item["item_type"],
                chosen_option_id=chosen.get(int(item["index"])),
                correct_option_id=str(item["correct_option_id"]),
                correct=chosen.get(int(item["index"])) == item["correct_option_id"],
                explanation=str(item.get("explanation", "")),
            )
            for item in key_items
        ]

    async def start_lesson_quiz(
        self, user: User, lesson_id: int
    ) -> QuizStartResponse:
        lesson = (
            await self.db.execute(select(Lesson).where(Lesson.id == lesson_id))
        ).scalar_one_or_none()
        if lesson is None or not lesson.visible or lesson.level not in reached_levels(user):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lesson not found in your learning path",
            )

        lesson_status = await PathService(self.db).lesson_status(user, lesson)
        if lesson_status == STATUS_LOCKED:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Lesson is locked; complete its prerequisites first",
            )

        seed = random.SystemRandom().randrange(1, 2**31)
        questions, key = await self.build_lesson_questions(lesson, seed=seed)
        attempt = QuizAttempt(
            user_id=user.id,
            lesson_id=lesson.id,
            kind="lesson",
            seed=seed,
            questions_json=[question.model_dump() for question in questions],
            answer_key_json=key,
            status="open",
            total=len(questions),
        )
        self.db.add(attempt)

        if lesson_status != STATUS_COMPLETED:
            row = (
                await self.db.execute(
                    select(UserLesson).where(
                        UserLesson.user_id == user.id,
                        UserLesson.lesson_id == lesson.id,
                    )
                )
            ).scalar_one_or_none()
            if row is None:
                self.db.add(
                    UserLesson(
                        user_id=user.id,
                        lesson_id=lesson.id,
                        status=STATUS_IN_PROGRESS,
                    )
                )

        await self.db.commit()
        assert attempt.id is not None
        logger.info(
            "user_id=%d started lesson quiz lesson_id=%d attempt_id=%d",
            user.id,
            lesson.id,
            attempt.id,
        )
        return QuizStartResponse(
            attempt_id=attempt.id,
            lesson_id=lesson.id,
            total=len(questions),
            questions=questions,
        )

    async def _source_deck(self, user_id: int, lesson_id: int | None) -> Deck:
        title = (
            await self.db.execute(select(Lesson.title).where(Lesson.id == lesson_id))
        ).scalar_one_or_none()
        if title is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Lesson not found",
            )
        name = f"{LESSON_DECK_PREFIX}{title}"
        deck = (
            await self.db.execute(
                select(Deck).where(Deck.user_id == user_id, Deck.name == name)
            )
        ).scalar_one_or_none()
        if deck is None:
            deck = Deck(user_id=user_id, name=name, is_default=False)
            self.db.add(deck)
            await self.db.flush()
        return deck

    @staticmethod
    def _card_back(qtype: QuizType, word: Word) -> tuple[str | None, str | None]:
        if qtype in ("root", "root_family"):
            return word.root, "root"
        if qtype in ("meaning", "word"):
            return word.translation_en, "meaning"
        if qtype == "fill_blank":
            return word.translation_en, "fill in the verse"
        return pos_label(word.pos_tag) or word.pos_tag, "part of speech"

    async def _record_mistakes(
        self, user: User, attempt: QuizAttempt, wrong_items: list[dict[str, Any]]
    ) -> list[int]:
        if not wrong_items:
            return []

        deck = await self._source_deck(user.id, attempt.lesson_id)
        word_ids = {
            int(item["word_id"])
            for item in wrong_items
            if item.get("word_id") is not None
        }
        if not word_ids:
            return []
        words = {
            word.id: (word, surah_number, ayah_number)
            for word, surah_number, ayah_number in (
                await self.db.execute(
                    select(Word, Surah.number, Verse.ayah_number)
                    .join(Verse, Verse.id == Word.verse_id)
                    .join(Surah, Surah.id == Verse.surah_id)
                    .where(Word.id.in_(word_ids))
                )
            ).all()
        }
        known = {
            (word_id, item_type): card_id
            for card_id, word_id, item_type in (
                await self.db.execute(
                    select(SRSCard.id, SRSCard.word_id, SRSCard.item_type).where(
                        SRSCard.user_id == user.id,
                        SRSCard.deck_id == deck.id,
                        SRSCard.word_id.in_(word_ids),
                    )
                )
            ).all()
        }

        wanted: list[tuple[int, str]] = []
        new: dict[tuple[int, str], SRSCardCreate] = {}
        for item in wrong_items:
            if item.get("word_id") is None:
                continue
            word_id = int(item["word_id"])
            qtype: QuizType = item["item_type"]
            item_type = ITEM_TYPE_BY_QUIZ[qtype]
            key = (word_id, item_type)
            if key not in known and key not in new:
                if word_id not in words:
                    continue
                word, surah_number, ayah_number = words[word_id]
                back, hint = self._card_back(qtype, word)
                if qtype not in ("root", "root_family", "pos") and item.get("gloss"):
                    back = str(item["gloss"])
                if not back:
                    continue
                new[key] = SRSCardCreate(
                    item_type=item_type,
                    front=word.text_uthmani,
                    back=back,
                    hint=hint,
                    word_id=word.id,
                    deck_id=deck.id,
                    surah_number=surah_number,
                    ayah_number=ayah_number,
                )
            wanted.append(key)
        if new:
            cards = await SRSService(self.db).add_checked_cards(user.id, list(new.values()))
            known.update(zip(new, (card.id for card in cards), strict=True))
        return [known[key] for key in wanted]

    async def submit_quiz(
        self, user: User, attempt_id: int, answers: list[Any]
    ) -> QuizSubmitResponse:
        attempt = (
            await self.db.execute(
                select(QuizAttempt).where(
                    QuizAttempt.id == attempt_id,
                    QuizAttempt.user_id == user.id,
                )
            )
        ).scalar_one_or_none()
        if attempt is None or attempt.kind != "lesson":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Quiz attempt not found",
            )
        if attempt.status != "open":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Quiz attempt was already submitted",
            )

        key_items: list[dict[str, Any]] = list(attempt.answer_key_json)
        key_by_index = {int(item["index"]): item for item in key_items}
        options_by_index = {
            int(question["index"]): {
                str(option["id"]) for option in question["options"]
            }
            for question in attempt.questions_json
        }
        chosen = self._validate_answers(answers, key_by_index, options_by_index)

        results = self._results(key_items, chosen)
        correct = sum(result.correct for result in results)

        self.db.add_all(
            [
                QuizAnswer(
                    attempt_id=attempt.id,
                    question_index=index,
                    option_id=option_id,
                    is_correct=option_id
                    == key_by_index[index]["correct_option_id"],
                    explanation=key_by_index[index].get("explanation"),
                )
                for index, option_id in chosen.items()
            ]
        )

        wrong_items = [
            item
            for item in key_items
            if chosen.get(int(item["index"])) != item["correct_option_id"]
        ]
        srs_card_ids = await self._record_mistakes(user, attempt, wrong_items)

        prior_submissions = (
            await self.db.execute(
                select(func.count())
                .select_from(QuizAttempt)
                .where(
                    QuizAttempt.user_id == user.id,
                    QuizAttempt.lesson_id == attempt.lesson_id,
                    QuizAttempt.kind == "lesson",
                    QuizAttempt.status == "submitted",
                    QuizAttempt.id != attempt.id,
                )
            )
        ).scalar_one()
        xp_awarded = 0 if prior_submissions else XP_PER_CORRECT * correct

        progress = ProgressService(self.db)
        progress.award_xp(user, xp_awarded, "quiz", attempt.id)
        await progress.apply_activity(user.id, datetime.now(UTC).date())
        attempt.status = "submitted"
        attempt.score = correct
        attempt.completed_at = datetime.now(UTC)
        await self.db.flush()
        await progress.check_and_award_badges(user.id)
        await self.db.commit()

        logger.info(
            "user_id=%d submitted attempt_id=%d score=%d/%d xp=%d",
            user.id,
            attempt.id,
            correct,
            attempt.total,
            xp_awarded,
        )
        return QuizSubmitResponse(
            attempt_id=attempt.id,
            lesson_id=attempt.lesson_id,
            score=correct,
            correct=correct,
            total=attempt.total,
            passed=correct >= QUIZ_PASS_CORRECT,
            xp_awarded=xp_awarded,
            results=results,
            srs_card_ids=srs_card_ids,
        )

    async def submit_assessment(
        self, user: User, answers: list[Any]
    ) -> AssessmentResultResponse:
        questions, key = await self.build_assessment()
        key_by_index = {int(item["index"]): item for item in key}
        options_by_index = {
            question.index: {option.id for option in question.options}
            for question in questions
        }
        chosen = self._validate_answers(answers, key_by_index, options_by_index)

        results = self._results(key, chosen)
        correct = sum(result.correct for result in results)
        previous_level = user.level
        placed_level = max(placement_for_score(correct), previous_level, key=LEVELS.index)
        user.level = placed_level
        self.db.add(
            AssessmentAttempt(
                user_id=user.id,
                score=correct,
                placed_level=placed_level,
                answers_json=[
                    {
                        "index": index,
                        "option_id": option_id,
                        "correct": option_id
                        == key_by_index[index]["correct_option_id"],
                    }
                    for index, option_id in sorted(chosen.items())
                ],
            )
        )
        await self.db.commit()
        logger.info(
            "user_id=%d assessment score=%d/%d placed=%s (was %s)",
            user.id,
            correct,
            len(questions),
            placed_level,
            previous_level,
        )
        return AssessmentResultResponse(
            score=correct,
            total=len(questions),
            correct=correct,
            placed_level=placed_level,
            previous_level=previous_level,
            skills=[
                AssessmentSkill(
                    type=kind,
                    correct=sum(r.correct for r in results if r.question_type == kind),
                    total=sum(r.question_type == kind for r in results),
                )
                for kind in dict.fromkeys(result.question_type for result in results)
            ],
            results=results,
        )
