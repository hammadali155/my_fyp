from __future__ import annotations

from app.db.word_groups import WordGroup
from app.services.lesson_seed import (
    LEVEL_BANDS,
    LessonPlan,
    band_for,
    group_members,
    order_lessons,
)
from app.services.vocabulary_content import LessonToken


def _plan(key: str, frequency: int, occurrences: int = 0) -> LessonPlan:
    return LessonPlan(key, key, key, frequency, occurrences, 1, [])


def _token(word_id: int, text: str, lemma: str, pos_tag: str) -> LessonToken:
    return LessonToken(
        word_id, 1, word_id, text, lemma, None, pos_tag, None, None, "gloss", False, False
    )


def test_most_frequent_word_comes_first() -> None:
    ordered = order_lessons([_plan("rare", 3), _plan("common", 900), _plan("middle", 40)])

    assert [plan.key for plan in ordered] == ["common", "middle", "rare"]


def test_equal_words_are_ordered_by_root_total_then_key() -> None:
    ordered = order_lessons([_plan("c", 5, 7), _plan("b", 5, 7), _plan("a", 5, 9)])

    assert [plan.key for plan in ordered] == ["a", "b", "c"]


def test_bands_place_lessons_by_rank() -> None:
    assert band_for(1, LEVEL_BANDS) == ("beginner", 1)
    assert band_for(40, LEVEL_BANDS) == ("beginner", 40)
    assert band_for(41, LEVEL_BANDS) == ("intermediate", 1)
    assert band_for(121, LEVEL_BANDS) == ("advanced", 1)
    assert band_for(401, LEVEL_BANDS) is None


def test_group_members_match_lemma_and_part_of_speech() -> None:
    group = WordGroup("demo", "Demo", members=(("مَا", ("REL",)), ("مِن", ("P",))))
    tokens = [
        _token(1, "مَا", "مَا", "REL"),
        _token(2, "مَا", "مَا", "NEG"),
        _token(3, "مِنَ", "مِن", "P"),
    ]

    members = group_members(tokens, group)

    assert [[t.word_id for t in member] for member in members] == [[1], [3]]
