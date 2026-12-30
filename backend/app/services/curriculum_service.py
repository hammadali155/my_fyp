from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.curriculum import SURAH_GOALS
from app.models.curriculum import (
    Concept,
    ConceptExample,
    ConceptExercise,
    ConceptMastery,
    ConceptPrerequisite,
)
from app.models.quran import Surah, Verse, Word
from app.models.srs import SRSCard
from app.models.user import User
from app.schemas.curriculum import (
    ConceptCard,
    ConceptDetailResponse,
    ConceptListResponse,
    ConceptStatus,
    CurriculumVerse,
    ExerciseAnswerResponse,
    ExerciseItem,
    ExerciseOption,
    PracticeResponse,
    RuleSection,
    SurahGoalResponse,
    VerseWord,
    WorkedExample,
)
from app.services.mastery import P_INITIAL, is_mastered, update_mastery
from app.services.progress_service import ProgressService

logger = get_logger("services.curriculum")

PRACTICE_SIZE = 5
CANDIDATES_PER_ANSWER = 5
CONCEPT_MASTERY_XP = 20


def choose_examples(
    examples: Iterable[ConceptExample],
    known_lemmas: set[str],
    seen_word_ids: set[int],
    count: int,
    rng: random.Random,
) -> list[ConceptExample]:
    """Prefer unseen examples whose other words the learner already knows."""

    def unfamiliar(example: ConceptExample) -> float:
        rarity = example.lemma_rarity
        new = sum(value for lemma, value in rarity.items() if lemma not in known_lemmas)
        return new / max(len(rarity), 1)

    groups: dict[str, list[ConceptExample]] = defaultdict(list)
    for example in examples:
        groups["pick" if example.option_word_ids else example.answer].append(example)

    pools: list[list[ConceptExample]] = []
    for items in groups.values():
        items.sort(key=lambda e: (e.word_id in seen_word_ids, unfamiliar(e), e.word_id))
        size = max(CANDIDATES_PER_ANSWER, count if len(groups) == 1 else 0)
        pool = items[:size]
        if len(groups) == 1:
            pool = items[: size * 2]
        rng.shuffle(pool)
        pools.append(pool)
    rng.shuffle(pools)

    chosen: list[ConceptExample] = []
    while len(chosen) < count and any(pools):
        for pool in pools:
            if pool and len(chosen) < count:
                chosen.append(pool.pop())
    rng.shuffle(chosen)
    return chosen


class CurriculumService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _state(self, user_id: int) -> list[tuple[Concept, ConceptCard]]:
        concepts = (
            await self.db.execute(select(Concept).order_by(Concept.sequence.asc()))
        ).scalars().all()
        requires: dict[int, set[int]] = defaultdict(set)
        for concept_id, required_id in (
            await self.db.execute(
                select(ConceptPrerequisite.concept_id, ConceptPrerequisite.requires_concept_id)
            )
        ).all():
            requires[concept_id].add(required_id)
        mastery = {
            row.concept_id: row
            for row in (
                await self.db.execute(
                    select(ConceptMastery).where(ConceptMastery.user_id == user_id)
                )
            ).scalars()
        }

        show_drafts = get_settings().curriculum_show_drafts
        slugs = {concept.id: concept.slug for concept in concepts}
        visible: set[int] = set()
        state: list[tuple[Concept, ConceptCard]] = []
        for concept in concepts:
            approved = concept.review_status == "approved" or show_drafts
            if not approved or not requires[concept.id] <= visible:
                continue
            visible.add(concept.id)
            row = mastery.get(concept.id)
            current: ConceptStatus
            if row is not None and row.mastered_at is not None:
                current = "mastered"
            elif any(
                (done := mastery.get(item)) is None or done.mastered_at is None
                for item in requires[concept.id]
            ):
                current = "locked"
            else:
                current = "in_progress" if row is not None else "available"
            state.append(
                (
                    concept,
                    ConceptCard(
                        slug=concept.slug,
                        title=concept.title,
                        title_ar=concept.title_ar,
                        strand=concept.strand,
                        sequence=concept.sequence,
                        summary=concept.summary,
                        status=current,
                        mastery=round(row.score, 3) if row is not None else 0.0,
                        attempts=row.attempts if row is not None else 0,
                        requires=sorted(slugs[item] for item in requires[concept.id]),
                        review_status=concept.review_status,
                    ),
                )
            )
        return state

    @staticmethod
    def _next(cards: Iterable[ConceptCard]) -> str | None:
        return next((c.slug for c in cards if c.status in ("in_progress", "available")), None)

    async def _open_concept(self, user_id: int, slug: str) -> tuple[Concept, ConceptCard]:
        found = next((item for item in await self._state(user_id) if item[0].slug == slug), None)
        if found is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Concept not found")
        if found[1].status == "locked":
            raise HTTPException(
                status.HTTP_409_CONFLICT, "Concept is locked; master its prerequisites first"
            )
        return found

    async def _verses(self, verse_ids: set[int]) -> dict[int, CurriculumVerse]:
        if not verse_ids:
            return {}
        words: dict[int, list[VerseWord]] = defaultdict(list)
        for word_id, verse_id, text in (
            await self.db.execute(
                select(Word.id, Word.verse_id, Word.text_uthmani)
                .where(Word.verse_id.in_(verse_ids))
                .order_by(Word.verse_id, Word.position)
            )
        ).all():
            words[verse_id].append(VerseWord(word_id=word_id, text_uthmani=text))
        rows = (
            await self.db.execute(
                select(Verse, Surah.number)
                .join(Surah, Surah.id == Verse.surah_id)
                .where(Verse.id.in_(verse_ids))
            )
        ).all()
        return {
            verse.id: CurriculumVerse(
                surah_number=number,
                ayah_number=verse.ayah_number,
                text_uthmani=verse.text_uthmani,
                translation_en=verse.translation_en,
                words=words[verse.id],
            )
            for verse, number in rows
        }

    async def list_concepts(self, user: User) -> ConceptListResponse:
        cards = [card for _, card in await self._state(user.id)]
        return ConceptListResponse(
            concepts=cards,
            mastered=sum(card.status == "mastered" for card in cards),
            total=len(cards),
            next_concept=self._next(cards),
        )

    async def get_concept(self, user: User, slug: str) -> ConceptDetailResponse:
        concept, card = await self._open_concept(user.id, slug)
        worked = concept.content_json["worked"]
        verses = await self._verses({item["verse_id"] for item in worked})
        texts = {
            word.word_id: word.text_uthmani for verse in verses.values() for word in verse.words
        }
        return ConceptDetailResponse(
            **card.model_dump(),
            rule=[RuleSection(**item) for item in concept.content_json["rule"]],
            worked_examples=[
                WorkedExample(
                    word_id=item["word_id"],
                    word_text=texts[item["word_id"]],
                    note=item["note"],
                    verse=verses[item["verse_id"]],
                )
                for item in worked
            ],
        )

    async def _known_lemmas(self, user_id: int) -> set[str]:
        rows = (
            await self.db.execute(
                select(Word.lemma)
                .join(SRSCard, SRSCard.word_id == Word.id)
                .where(SRSCard.user_id == user_id, SRSCard.state.in_(("review", "graduated")))
                .distinct()
            )
        ).scalars().all()
        return {lemma for lemma in rows if lemma}

    async def practice(self, user: User, slug: str) -> PracticeResponse:
        concept, _ = await self._open_concept(user.id, slug)
        history = (
            await self.db.execute(
                select(ConceptExercise)
                .where(
                    ConceptExercise.user_id == user.id,
                    ConceptExercise.concept_id == concept.id,
                )
                .order_by(ConceptExercise.id.asc())
            )
        ).scalars().all()
        exercises = [item for item in history if item.answered_at is None][:PRACTICE_SIZE]
        if len(exercises) < PRACTICE_SIZE:
            exercises += await self._create_exercises(
                user.id, concept, PRACTICE_SIZE - len(exercises), history
            )
        if not exercises:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "This concept has no practice examples yet"
            )
        verses = await self._verses({item.verse_id for item in exercises})
        return PracticeResponse(
            concept=slug,
            exercises=[
                ExerciseItem(
                    id=item.id,
                    prompt=item.prompt,
                    highlight_word_id=item.highlight_word_id,
                    verse=verses[item.verse_id],
                    options=[ExerciseOption(**option) for option in item.options_json],
                )
                for item in exercises
            ],
        )

    async def _create_exercises(
        self, user_id: int, concept: Concept, count: int, history: Iterable[ConceptExercise]
    ) -> list[ConceptExercise]:
        open_words = {item.word_id for item in history if item.answered_at is None}
        examples = (
            await self.db.execute(
                select(ConceptExample).where(ConceptExample.concept_id == concept.id)
            )
        ).scalars().all()
        chosen = choose_examples(
            [example for example in examples if example.word_id not in open_words],
            await self._known_lemmas(user_id),
            {item.word_id for item in history},
            count,
            random.Random(),
        )
        word_ids = {example.word_id for example in chosen}
        for example in chosen:
            word_ids.update(example.option_word_ids)
            if example.context_word_id is not None:
                word_ids.add(example.context_word_id)
        texts: dict[int, str] = {
            word_id: text
            for word_id, text in (
                await self.db.execute(
                    select(Word.id, Word.text_uthmani).where(Word.id.in_(word_ids))
                )
            ).all()
        }
        content = concept.content_json
        labels: dict[str, str] = content["labels"]
        created: list[ConceptExercise] = []
        for example in chosen:
            picking = bool(example.option_word_ids)
            context = texts.get(example.context_word_id or 0, "")
            options = (
                [{"id": str(item), "text": texts[item]} for item in example.option_word_ids]
                if picking
                else [{"id": key, "text": label} for key, label in labels.items()]
            )
            created.append(
                ConceptExercise(
                    user_id=user_id,
                    concept_id=concept.id,
                    verse_id=example.verse_id,
                    word_id=example.word_id,
                    highlight_word_id=example.context_word_id if picking else example.word_id,
                    prompt=content["prompt"].format(context=context),
                    explanation=content["explanation"].format(
                        word=texts[example.word_id],
                        context=context,
                        answer=labels.get(example.answer, ""),
                    ),
                    options_json=options,
                    correct_option_id=example.answer,
                )
            )
        self.db.add_all(created)
        await self.db.commit()
        return created

    async def answer(self, user: User, exercise_id: int, option_id: str) -> ExerciseAnswerResponse:
        exercise = (
            await self.db.execute(
                select(ConceptExercise).where(
                    ConceptExercise.id == exercise_id, ConceptExercise.user_id == user.id
                )
            )
        ).scalar_one_or_none()
        if exercise is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Exercise not found")
        if exercise.answered_at is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, "Exercise was already answered")
        if option_id not in {option["id"] for option in exercise.options_json}:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Unknown option")

        before = {card.slug: card.status for _, card in await self._state(user.id)}
        now = datetime.now(UTC)
        correct = option_id == exercise.correct_option_id
        exercise.chosen_option_id = option_id
        exercise.is_correct = correct
        exercise.answered_at = now

        row = await self.db.get(ConceptMastery, (user.id, exercise.concept_id))
        if row is None:
            row = ConceptMastery(
                user_id=user.id,
                concept_id=exercise.concept_id,
                score=P_INITIAL,
                attempts=0,
                correct=0,
            )
            self.db.add(row)
        row.score = update_mastery(row.score, correct, len(exercise.options_json))
        row.attempts += 1
        row.correct += int(correct)

        progress = ProgressService(self.db)
        await progress.apply_activity(user.id, now.date())
        xp = 0
        if row.mastered_at is None and is_mastered(row.score, row.attempts):
            row.mastered_at = now
            xp = CONCEPT_MASTERY_XP
            progress.award_xp(user, xp, "concept", exercise.concept_id)
        await self.db.flush()
        if xp:
            await progress.check_and_award_badges(user.id)
        after = await self._state(user.id)
        await self.db.commit()
        logger.info(
            "user_id=%d concept_id=%d correct=%s mastery=%.3f",
            user.id,
            exercise.concept_id,
            correct,
            row.score,
        )
        return ExerciseAnswerResponse(
            exercise_id=exercise.id,
            correct=correct,
            correct_option_id=exercise.correct_option_id,
            explanation=exercise.explanation,
            mastery=round(row.score, 3),
            attempts=row.attempts,
            mastered=row.mastered_at is not None,
            xp_awarded=xp,
            unlocked=[
                card.slug
                for _, card in after
                if before.get(card.slug) == "locked" and card.status != "locked"
            ],
        )

    async def get_goal(self, user: User, surah_number: int) -> SurahGoalResponse:
        slugs = SURAH_GOALS.get(surah_number)
        surah = (
            await self.db.execute(select(Surah).where(Surah.number == surah_number))
        ).scalar_one_or_none()
        cards = [
            card for _, card in await self._state(user.id) if slugs and card.slug in slugs
        ]
        if surah is None or not cards:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "No learning goal for this surah yet")
        verse_ids = (
            await self.db.execute(
                select(Verse.id).where(Verse.surah_id == surah.id).order_by(Verse.ayah_number)
            )
        ).scalars().all()
        verses = await self._verses(set(verse_ids))
        return SurahGoalResponse(
            surah_number=surah.number,
            name_arabic=surah.name_arabic,
            name_transliteration=surah.name_transliteration,
            verses=[verses[verse_id] for verse_id in verse_ids],
            concepts=cards,
            mastered=sum(card.status == "mastered" for card in cards),
            total=len(slugs or ()),
            next_concept=self._next(cards),
        )
