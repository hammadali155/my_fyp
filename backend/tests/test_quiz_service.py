from __future__ import annotations

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.path import Lesson
from app.models.quran import Verse
from app.services.lesson_seed import seed_lessons
from app.services.quiz_service import QuizService

TINY_BANDS = {
    "beginner": (1, 2),
    "intermediate": (3, 8),
    "advanced": (9, 30),
}


async def _first_lesson(db: AsyncSession) -> Lesson:
    await seed_lessons(db, bands=TINY_BANDS, min_occurrences=1)
    await db.commit()
    return (
        await db.execute(select(Lesson).where(Lesson.root == "كتب"))
    ).scalar_one()


async def test_lesson_quiz_has_five_questions_and_four_options(
    db_session: AsyncSession, seed_quiz_data: None
) -> None:
    lesson = await _first_lesson(db_session)
    questions, key = await QuizService(db_session).build_lesson_questions(
        lesson, seed=1234
    )

    assert len(questions) == 5
    assert [q.type for q in questions] == [
        "meaning",
        "word",
        "fill_blank",
        "root_family",
        "word",
    ]
    assert len(key) == 5
    assert [item["index"] for item in key] == [1, 2, 3, 4, 5]
    for question in questions:
        assert len(question.options) == 4
        assert len({option.id for option in question.options}) == 4
        assert all(isinstance(option.id, str) for option in question.options)
        assert all(option.text for option in question.options)


async def test_questions_do_not_leak_the_answer_key(
    db_session: AsyncSession, seed_quiz_data: None
) -> None:
    lesson = await _first_lesson(db_session)
    questions, key = await QuizService(db_session).build_lesson_questions(
        lesson, seed=99
    )

    for question, item in zip(questions, key, strict=True):
        dumped = question.model_dump()
        assert "correct_option_id" not in dumped
        assert "answer_key" not in dumped
        assert item["correct_option_id"] in {
            option.id for option in question.options
        }


async def test_builder_is_deterministic_for_one_seed(
    db_session: AsyncSession, seed_quiz_data: None
) -> None:
    lesson = await _first_lesson(db_session)
    service = QuizService(db_session)
    first, first_key = await service.build_lesson_questions(lesson, seed=7)
    second, second_key = await service.build_lesson_questions(lesson, seed=7)

    assert [q.model_dump() for q in first] == [q.model_dump() for q in second]
    assert first_key == second_key


async def test_fill_blank_shows_the_ayah_with_only_the_answer_missing(
    db_session: AsyncSession, seed_quiz_data: None
) -> None:
    lesson = await _first_lesson(db_session)
    questions, key = await QuizService(db_session).build_lesson_questions(
        lesson, seed=5
    )
    fill = next(q for q in questions if q.type == "fill_blank")
    answer = key[fill.index - 1]["correct_option_id"]

    stored = (
        await db_session.execute(select(Verse).where(Verse.id == fill.verse_id))
    ).scalar_one()
    assert fill.verse is not None
    shown = [word.text_uthmani for word in fill.verse.words]
    assert shown.count(None) == 1
    assert fill.hidden_position == shown.index(None) + 1
    assert " ".join(text or answer for text in shown) == stored.text_uthmani
    assert fill.verse.translation_en == stored.translation_en
    assert answer not in fill.model_dump_json(exclude={"options"})
    assert fill.word_id is None
    assert fill.highlight_word_id is None


async def test_meaning_question_highlights_its_word_and_hides_the_translation(
    db_session: AsyncSession, seed_quiz_data: None
) -> None:
    lesson = await _first_lesson(db_session)
    questions, _ = await QuizService(db_session).build_lesson_questions(
        lesson, seed=11
    )
    meaning = questions[0]

    assert meaning.verse is not None
    assert meaning.highlight_word_id in {word.word_id for word in meaning.verse.words}
    assert meaning.verse.translation_en is None


async def test_lesson_from_the_old_seed_asks_for_a_refresh(
    db_session: AsyncSession, seed_quiz_data: None
) -> None:
    lesson = await _first_lesson(db_session)
    lesson.content_json = {"forms": []}

    with pytest.raises(HTTPException) as exc_info:
        await QuizService(db_session).build_lesson_questions(lesson, seed=1)

    assert exc_info.value.status_code == 409
    assert "seed_lessons.py" in str(exc_info.value.detail)


async def test_every_question_has_exactly_one_correct_option_and_unique_options(
    db_session: AsyncSession, seed_quiz_data: None
) -> None:
    lesson = await _first_lesson(db_session)
    questions, key = await QuizService(db_session).build_lesson_questions(
        lesson, seed=31
    )

    for question, item in zip(questions, key, strict=True):
        option_ids = [option.id for option in question.options]
        option_texts = [option.text for option in question.options]
        assert len(option_ids) == len(set(option_ids)) == 4
        assert len(option_texts) == len(set(option_texts)) == 4
        assert option_ids.count(item["correct_option_id"]) == 1
        correct_text = next(
            option.text
            for option in question.options
            if option.id == item["correct_option_id"]
        )
        for option in question.options:
            if option.id != item["correct_option_id"]:
                assert option.text != correct_text


async def test_insufficient_distractors_returns_a_clear_409(
    db_session: AsyncSession, seed_quran_data: None
) -> None:
    await seed_lessons(db_session, bands=TINY_BANDS, min_occurrences=1)
    await db_session.commit()
    lesson = (await db_session.execute(select(Lesson).limit(1))).scalar_one()

    with pytest.raises(HTTPException) as exc_info:
        await QuizService(db_session).build_lesson_questions(lesson, seed=1)

    assert exc_info.value.status_code == 409
    assert "wrong options" in str(exc_info.value.detail)
