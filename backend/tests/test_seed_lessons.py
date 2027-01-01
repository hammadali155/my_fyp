from __future__ import annotations

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.path import Lesson, LessonPrerequisite, LessonWord
from app.models.quran import Verse, Word
from app.services.lesson_seed import seed_lessons

TINY_BANDS = {
    "beginner": (1, 2),
    "intermediate": (3, 8),
    "advanced": (9, 30),
}
LEVELS = ("beginner", "intermediate", "advanced")


async def _seed(db: AsyncSession) -> list[Lesson]:
    await seed_lessons(db, bands=TINY_BANDS, min_occurrences=1)
    await db.commit()
    db.expire_all()
    lessons = (
        await db.execute(select(Lesson).where(Lesson.visible.is_(True)))
    ).scalars().all()
    return sorted(lessons, key=lambda item: (LEVELS.index(item.level), item.sequence))


async def test_most_frequent_word_is_the_first_lesson(
    db_session: AsyncSession, seed_quiz_data: None
) -> None:
    lessons = await _seed(db_session)

    first = lessons[0]
    assert first.root == "كتب"
    assert (first.level, first.sequence) == ("beginner", 1)
    assert first.title == "A written book · كِتَابٌ"
    assert first.content_json["rank"] == 1
    assert first.content_json["occurrences"] == 2
    assert first.content_json["root_letters"] == "ك ت ب"
    assert [lesson.content_json["rank"] for lesson in lessons] == list(
        range(1, len(lessons) + 1)
    )


async def test_every_word_has_an_ayah_taken_from_the_corpus(
    db_session: AsyncSession, seed_quiz_data: None
) -> None:
    lessons = await _seed(db_session)

    for lesson in lessons:
        for word in lesson.content_json["words"]:
            assert word["examples"]
            for example in word["examples"]:
                verse = await db_session.get(Verse, example["verse_id"])
                target = await db_session.get(Word, example["word_id"])
                assert verse is not None and target is not None
                assert example["text_uthmani"] == verse.text_uthmani
                assert example["translation_en"] == verse.translation_en
                assert target.verse_id == verse.id
                assert " ".join(w["text_uthmani"] for w in example["words"]) == (
                    verse.text_uthmani
                )


async def test_ayah_that_differs_from_its_words_is_never_shown(
    db_session: AsyncSession, seed_quiz_data: None
) -> None:
    lessons = await _seed(db_session)

    assert "حمد" not in {lesson.root for lesson in lessons}


async def test_lesson_words_follow_the_lesson_content(
    db_session: AsyncSession, seed_quiz_data: None
) -> None:
    for lesson in await _seed(db_session):
        rows = (
            await db_session.execute(
                select(LessonWord)
                .where(LessonWord.lesson_id == lesson.id)
                .order_by(LessonWord.sort_order)
            )
        ).scalars().all()
        assert {row.kind for row in rows} == {"form"}
        assert [row.word_id for row in rows] == [
            word["word_id"] for word in lesson.content_json["words"]
        ]


async def test_each_lesson_requires_the_one_before_it(
    db_session: AsyncSession, seed_quiz_data: None
) -> None:
    lessons = await _seed(db_session)
    links = (await db_session.execute(select(LessonPrerequisite))).scalars().all()

    assert {(link.lesson_id, link.requires_lesson_id) for link in links} == {
        (current.id, previous.id)
        for previous, current in zip(lessons, lessons[1:], strict=False)
    }


async def test_seeding_again_changes_nothing(
    db_session: AsyncSession, seed_quiz_data: None
) -> None:
    async def snapshot() -> list[tuple[int, str, str, int]]:
        return [(x.id, x.title, x.level, x.sequence) for x in await _seed(db_session)]

    first = await snapshot()
    words = select(func.count()).select_from(LessonWord)
    before = (await db_session.execute(words)).scalar_one()

    assert await snapshot() == first
    assert (await db_session.execute(words)).scalar_one() == before


async def test_reordering_keeps_lesson_ids_and_hidden_choice(
    db_session: AsyncSession, seed_quiz_data: None
) -> None:
    before = {lesson.root: lesson.id for lesson in await _seed(db_session)}
    await db_session.execute(
        update(Lesson).where(Lesson.root == "نور").values(visible=False)
    )
    await db_session.execute(
        update(Word).where(Word.root.in_(["كتب", "بوب"])).values(root="بوب")
    )
    await db_session.commit()

    lessons = await _seed(db_session)
    after = {lesson.root: lesson.id for lesson in lessons}

    assert lessons[0].root == "بوب"
    assert "نور" not in after
    assert all(before[root] == lesson_id for root, lesson_id in after.items())


async def test_lesson_without_words_is_hidden_until_it_returns(
    db_session: AsyncSession, seed_quiz_data: None
) -> None:
    before = {lesson.root: lesson.id for lesson in await _seed(db_session)}
    await db_session.execute(update(Word).where(Word.root == "قلم").values(root=None))
    await db_session.commit()
    assert "قلم" not in {lesson.root for lesson in await _seed(db_session)}

    await db_session.execute(
        update(Word).where(Word.lemma == "قَلَم").values(root="قلم")
    )
    await db_session.commit()
    after = {lesson.root: lesson.id for lesson in await _seed(db_session)}

    assert after["قلم"] == before["قلم"]
