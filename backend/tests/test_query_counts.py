from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bookmark import Bookmark
from app.models.deck import Deck
from app.models.path import Lesson, QuizAttempt
from app.models.quran import Verse, Word
from app.models.user import User
from app.schemas.path import QuizAnswerRequest
from app.services.bookmark_service import BookmarkService
from app.services.deck_service import DeckService
from app.services.lesson_seed import seed_lessons
from app.services.progress_service import ProgressService
from app.services.quiz_service import QuizService


@contextmanager
def count_queries(db: AsyncSession) -> Iterator[list[str]]:
    engine = db.get_bind()
    statements: list[str] = []

    def record(_conn, _cursor, statement, *_args) -> None:
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", record)


async def test_listing_bookmarks_uses_one_query(
    db_session: AsyncSession, registered_user: dict, seed_quran_data
) -> None:
    user_id = int(registered_user["user"]["id"])
    verse_ids = (await db_session.execute(select(Verse.id).limit(3))).scalars().all()
    db_session.add_all([Bookmark(user_id=user_id, verse_id=item) for item in verse_ids])
    await db_session.commit()
    with count_queries(db_session) as statements:
        items = await BookmarkService(db_session).list(user_id)
    assert len(items) == len(verse_ids) > 1
    assert all(item.text_uthmani and item.surah_number for item in items)
    assert len(statements) == 1


async def test_listing_decks_uses_a_fixed_number_of_queries(
    db_session: AsyncSession, registered_user: dict, seed_quran_data
) -> None:
    user_id = int(registered_user["user"]["id"])
    decks = [Deck(user_id=user_id, name=f"Deck {index}") for index in range(4)]
    db_session.add_all(decks)
    await db_session.commit()
    word_id = (await db_session.execute(select(Word.id).limit(1))).scalar_one()
    await DeckService(db_session).add_words(user_id, decks[2].id, [word_id])
    with count_queries(db_session) as statements:
        listed = await DeckService(db_session).list_decks(user_id)
    assert {deck.name: deck.total_cards for deck in listed} == {
        "Deck 0": 0, "Deck 1": 0, "Deck 2": 1, "Deck 3": 0,
    }
    assert len(statements) <= 2


async def test_adding_words_does_not_query_per_word(
    db_session: AsyncSession, registered_user: dict, seed_quran_data
) -> None:
    user_id = int(registered_user["user"]["id"])
    deck = Deck(user_id=user_id, name="Bulk")
    db_session.add(deck)
    await db_session.commit()
    word_ids = list((await db_session.execute(select(Word.id).limit(4))).scalars().all())
    with count_queries(db_session) as statements:
        added, skipped, card_ids = await DeckService(db_session).add_words(
            user_id, deck.id, [*word_ids, word_ids[0]]
        )
    assert (added, skipped, len(card_ids)) == (4, 1, 4)
    assert sum(1 for item in statements if item.lstrip().startswith("SELECT")) <= 3


async def _open_quiz(db: AsyncSession, user: User) -> QuizAttempt:
    lesson = (
        await db.execute(
            select(Lesson).where(Lesson.level == "beginner").order_by(Lesson.sequence).limit(1)
        )
    ).scalar_one()
    questions, key = await QuizService(db).build_lesson_questions(lesson, seed=1)
    attempt = QuizAttempt(
        user_id=user.id,
        lesson_id=lesson.id,
        kind="lesson",
        seed=1,
        questions_json=[question.model_dump() for question in questions],
        answer_key_json=key,
        total=len(key),
    )
    db.add(attempt)
    await db.commit()
    return attempt


@pytest.mark.parametrize(("wrong", "limit"), [(0, 4), (1, 8), (5, 8)])
async def test_quiz_submit_does_not_query_per_mistake_or_badge(
    db_session: AsyncSession, registered_user: dict, seed_quiz_data, wrong: int, limit: int
) -> None:
    await seed_lessons(
        db_session,
        bands={"beginner": (1, 2), "intermediate": (3, 8), "advanced": (9, 30)},
        min_occurrences=1,
    )
    user = await db_session.get(User, int(registered_user["user"]["id"]))
    assert user is not None
    service = QuizService(db_session)
    for expected_wrong in (0, wrong):
        attempt = await _open_quiz(db_session, user)
        answers = [
            QuizAnswerRequest(
                index=item["index"],
                option_id=item["correct_option_id"]
                if item["index"] > expected_wrong
                else next(
                    option["id"]
                    for option in question["options"]
                    if option["id"] != item["correct_option_id"]
                ),
            )
            for item, question in zip(
                attempt.answer_key_json, attempt.questions_json, strict=True
            )
        ]
        with count_queries(db_session) as statements:
            result = await service.submit_quiz(user, attempt.id, answers)
    assert result.correct == 5 - wrong
    assert bool(result.srs_card_ids) == bool(wrong)
    reads = [statement for statement in statements if statement.startswith("SELECT")]
    assert len(reads) <= limit, "\n".join(reads)


async def test_checking_badges_uses_a_fixed_number_of_queries(
    db_session: AsyncSession, registered_user: dict
) -> None:
    user_id = int(registered_user["user"]["id"])
    service = ProgressService(db_session)
    await service.check_and_award_badges(user_id)
    await db_session.commit()
    with count_queries(db_session) as statements:
        assert await service.check_and_award_badges(user_id) == []
    assert len(statements) <= 2
