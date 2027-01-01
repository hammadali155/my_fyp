from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import delete, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.word_groups import WORD_GROUPS, WordGroup
from app.models.path import Lesson, LessonPrerequisite, LessonWord
from app.models.quran import Surah, Verse, Word
from app.services.frequency_service import PLACEHOLDER_ROOT
from app.services.vocabulary_content import (
    AyahInfo,
    LessonToken,
    WordChoice,
    choose_group_words,
    choose_words,
    same_text,
    spaced_root,
    words_json,
)
from app.services.word_texts import verse_tokens

logger = get_logger("services.lesson_seed")

LEVEL_ORDER = ("beginner", "intermediate", "advanced")
LEVEL_BANDS: dict[str, tuple[int, int]] = {
    "beginner": (1, 40),
    "intermediate": (41, 120),
    "advanced": (121, 400),
}
MIN_ROOT_OCCURRENCES = 3
MAX_ROOT_LESSONS = 300
EST_MINUTES = 10
RARE_RANK = 1000
PARKED_SEQUENCE = 100_000
CONTENT_VERSION = 2


@dataclass(frozen=True)
class LessonPlan:
    key: str
    root: str | None
    title: str
    frequency: int
    occurrences: int
    surah_count: int
    words: list[dict[str, Any]]


def _headline(text: str) -> str:
    return text[:1].upper() + text[1:]


def plan_lesson(
    key: str,
    root: str | None,
    title: str | None,
    tokens: Sequence[LessonToken],
    choices: Sequence[WordChoice],
    ayat: dict[int, AyahInfo],
    surah_of: dict[int, int],
) -> LessonPlan | None:
    """Build one lesson, or None when no ayah can illustrate its words."""
    words = words_json(choices, ayat)
    if not words:
        return None
    top = words[0]
    counts = Counter(
        token.text if token.lemma in (None, PLACEHOLDER_ROOT) else token.lemma for token in tokens
    )
    return LessonPlan(
        key=key,
        root=root,
        title=title or f"{_headline(top['gloss'])} · {top['text_uthmani']}",
        frequency=max(counts.values()),
        occurrences=len(tokens),
        surah_count=len({surah_of[token.verse_id] for token in tokens}),
        words=words,
    )


def order_lessons(plans: Sequence[LessonPlan]) -> list[LessonPlan]:
    """Start with the lesson whose main word occurs most often in the Quran."""
    return sorted(plans, key=lambda plan: (-plan.frequency, -plan.occurrences, plan.key))


def band_for(rank: int, bands: dict[str, tuple[int, int]]) -> tuple[str, int] | None:
    for level in LEVEL_ORDER:
        start, end = bands[level]
        if start <= rank <= end:
            return level, rank - start + 1
    return None


def group_members(tokens: Sequence[LessonToken], group: WordGroup) -> list[list[LessonToken]]:
    if group.texts:
        return [
            [t for t in tokens if t.pos_tag == "PRON" and t.text == text] for text in group.texts
        ]
    return [
        [t for t in tokens if t.pos_tag in tags and same_text(t.lemma or "") == same_text(lemma)]
        for lemma, tags in group.members
    ]


async def _load(
    db: AsyncSession,
) -> tuple[list[LessonToken], dict[int, AyahInfo], dict[int, int]]:
    tokens: list[LessonToken] = []
    by_verse: dict[int, list[LessonToken]] = defaultdict(list)
    rows = (
        await db.execute(
            select(
                Word.id,
                Word.verse_id,
                Word.position,
                Word.text_uthmani,
                Word.lemma,
                Word.root,
                Word.pos_tag,
                Word.tense,
                Word.pattern,
                Word.translation_en,
                Word.features_json,
            ).order_by(Word.verse_id, Word.position)
        )
    ).all()
    for row in rows:
        prefixed = suffixed = False
        for segment in (row.features_json or {}).get("segments", []):
            features = str(segment.get("features", "")).split("|")
            if features[0] == "PREFIX" and features[1] != "Al+":
                prefixed = True
            if features[0] == "SUFFIX" and features[1].startswith("PRON") and row.pos_tag != "V":
                suffixed = True
        token = LessonToken(
            word_id=row.id,
            verse_id=row.verse_id,
            position=row.position,
            text=row.text_uthmani,
            lemma=row.lemma,
            root=row.root,
            pos_tag=row.pos_tag,
            tense=row.tense,
            form=row.pattern,
            gloss=row.translation_en,
            prefixed=prefixed,
            suffixed=suffixed,
        )
        tokens.append(token)
        by_verse[row.verse_id].append(token)

    counts = Counter(token.lemma for token in tokens if token.lemma)
    ranked = sorted(counts, key=lambda lemma: (-counts[lemma], lemma))
    rarity = {lemma: min(i, RARE_RANK) / RARE_RANK for i, lemma in enumerate(ranked, start=1)}

    ayat: dict[int, AyahInfo] = {}
    surah_of: dict[int, int] = {}
    for verse, surah_number in (
        await db.execute(select(Verse, Surah.number).join(Surah, Surah.id == Verse.surah_id))
    ).all():
        surah_of[verse.id] = surah_number
        words = by_verse.get(verse.id, [])
        verified = " ".join(
            verse_tokens(verse.text_uthmani, len(words), verse.ayah_number == 1)
        )
        if not words or " ".join(word.text for word in words) != verified:
            continue
        values = [rarity.get(word.lemma or "", 1.0) for word in words]
        ayat[verse.id] = AyahInfo(
            surah_number=surah_number,
            ayah_number=verse.ayah_number,
            text_uthmani=verse.text_uthmani,
            translation_en=verse.translation_en,
            tokens=tuple(words),
            rarity=sum(values) / len(values),
        )
    return tokens, ayat, surah_of


def _content(plan: LessonPlan, rank: int, total_words: int) -> dict[str, Any]:
    first = plan.words[0]["examples"][0]
    return {
        "version": CONTENT_VERSION,
        "kind": "root" if plan.root else "words",
        "key": plan.key,
        "root": plan.root,
        "root_letters": spaced_root(plan.root) if plan.root else None,
        "rank": rank,
        "occurrences": plan.occurrences,
        "surah_count": plan.surah_count,
        "percent_of_quran": round(100 * plan.occurrences / total_words, 2),
        "words": plan.words,
        "forms": [
            {
                "word_id": word["word_id"],
                "count": word["count"],
                "text_uthmani": word["text_uthmani"],
                "lemma": word["lemma"],
                "pos_tag": word["pos_tag"],
                "gloss": word["gloss"],
            }
            for word in plan.words
        ],
        "example": {
            "surah_number": first["surah_number"],
            "ayah_number": first["ayah_number"],
            "text_uthmani": first["text_uthmani"],
            "translation_en": first["translation_en"],
        },
    }


def _lesson_key(lesson: Lesson) -> str:
    return lesson.root or str((lesson.content_json or {}).get("key", f"lesson-{lesson.id}"))


async def seed_lessons(
    db: AsyncSession,
    *,
    bands: dict[str, tuple[int, int]] = LEVEL_BANDS,
    min_occurrences: int = MIN_ROOT_OCCURRENCES,
) -> dict[str, int]:
    """Create or refresh the vocabulary lessons; the caller commits.

    Lessons are matched by root (or group key), so learners keep their progress
    when the order changes.
    """
    tokens, ayat, surah_of = await _load(db)

    by_root: dict[str, list[LessonToken]] = defaultdict(list)
    for token in tokens:
        if token.root and token.root != PLACEHOLDER_ROOT:
            by_root[token.root].append(token)
    roots = sorted(
        (root for root, found in by_root.items() if len(found) >= min_occurrences),
        key=lambda root: (-len(by_root[root]), root),
    )[:MAX_ROOT_LESSONS]

    plans = [
        plan_lesson(
            root, root, None, by_root[root], choose_words(by_root[root]), ayat, surah_of
        )
        for root in roots
    ]
    for group in WORD_GROUPS:
        members = group_members(tokens, group)
        found = [token for member in members for token in member]
        if found:
            choices = choose_group_words(members, group.extra_forms)
            plans.append(
                plan_lesson(group.key, None, group.title, found, choices, ayat, surah_of)
            )
    ordered = order_lessons([plan for plan in plans if plan is not None])

    existing = {
        _lesson_key(lesson): lesson
        for lesson in (
            await db.execute(select(Lesson).where(Lesson.module == "vocabulary"))
        ).scalars()
    }
    for lesson in existing.values():
        lesson.sequence = PARKED_SEQUENCE + lesson.id
    await db.flush()

    lessons: list[Lesson] = []
    used: list[LessonPlan] = []
    for rank, plan in enumerate(ordered, start=1):
        place = band_for(rank, bands)
        if place is None:
            break
        if plan.key in existing:
            lesson = existing.pop(plan.key)
            if lesson.content_json.get("retired"):
                lesson.visible = True
        else:
            lesson = Lesson(module="vocabulary", root=plan.root)
            db.add(lesson)
        lesson.title = plan.title
        lesson.level, lesson.sequence = place
        lesson.est_minutes = EST_MINUTES
        lesson.content_json = _content(plan, rank, len(tokens))
        lessons.append(lesson)
        used.append(plan)
    for lesson in existing.values():
        lesson.visible = False
        lesson.content_json = {**lesson.content_json, "retired": True}
    await db.flush()

    lesson_ids = [lesson.id for lesson in lessons]
    await db.execute(delete(LessonWord).where(LessonWord.lesson_id.in_(lesson_ids)))
    lesson_words = [
        {"lesson_id": lesson.id, "word_id": word["word_id"], "kind": "form", "sort_order": index}
        for lesson, plan in zip(lessons, used, strict=True)
        for index, word in enumerate(plan.words)
    ]
    if lesson_words:
        await db.execute(insert(LessonWord), lesson_words)

    await db.execute(
        delete(LessonPrerequisite).where(LessonPrerequisite.lesson_id.in_(lesson_ids))
    )
    prerequisites = [
        {"lesson_id": current, "requires_lesson_id": previous}
        for previous, current in zip(lesson_ids, lesson_ids[1:], strict=False)
    ]
    if prerequisites:
        await db.execute(insert(LessonPrerequisite), prerequisites)
    await db.flush()

    result = {"lessons": len(lessons), "words": len(lesson_words), "roots": len(roots)}
    logger.info("Seeded %(lessons)d lessons, %(words)d words, from %(roots)d roots", result)
    return result
