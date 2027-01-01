from __future__ import annotations

import random
from collections.abc import Sequence
from typing import Any

import pytest

from app.services.vocabulary_content import letters, meanings_overlap
from app.services.vocabulary_quiz import (
    Entry,
    VocabularyQuestion,
    VocabularyQuizError,
    build_quiz,
    lesson_entries,
)

NEARBY = [
    Entry(901, "كِتَابٌ", "a book", "N", "كتب"),
    Entry(902, "بَابٌ", "a door", "N", "بوب"),
    Entry(903, "نُورٌ", "a light", "N", "نور"),
    Entry(904, "قَلَمٌ", "a pen", "N", "قلم"),
    Entry(905, "خَرَجَ", "he left", "V", "خرج"),
]


def example(word_id: int, tokens: Sequence[str], target: int = 0) -> dict[str, Any]:
    return {
        "word_id": word_id,
        "verse_id": word_id,
        "surah_number": 1,
        "ayah_number": word_id,
        "text_uthmani": " ".join(tokens),
        "translation_en": "A hand-made sentence.",
        "words": [
            {"word_id": word_id + place - target, "text_uthmani": text}
            for place, text in enumerate(tokens)
        ],
    }


def word(
    word_id: int, text: str, gloss: str, examples: list[dict[str, Any]], tag: str = "N"
) -> dict[str, Any]:
    return {
        "word_id": word_id,
        "text_uthmani": text,
        "gloss": gloss,
        "pos_tag": tag,
        "examples": examples,
    }


def lesson(words: list[dict[str, Any]], root: str | None = "علم") -> dict[str, Any]:
    return {
        "kind": "root" if root else "words",
        "root": root,
        "root_letters": " ".join(root) if root else None,
        "words": words,
        "forms": words,
    }


def knowledge() -> dict[str, Any]:
    return lesson(
        [
            word(
                10,
                "عِلْمٌ",
                "knowledge",
                [example(10, ["عِلْمٌ", "نَافِعٌ"]), example(20, ["عِلْمٌ", "كَثِيرٌ"])],
            ),
            word(30, "عَالِمٌ", "a scholar", [example(30, ["عَالِمٌ", "جَلَسَ"])]),
            word(40, "يَعْلَمُ", "he knows", [example(40, ["يَعْلَمُ", "ٱلْوَلَدُ"])], "V"),
        ]
    )


def quiz(content: dict[str, Any], seed: int = 1) -> list[VocabularyQuestion]:
    return build_quiz(content, NEARBY[:2], NEARBY[2:], random.Random(seed))


def identity(question: VocabularyQuestion) -> tuple[str, str, int]:
    return question.type, question.prompt, question.word_id


@pytest.mark.parametrize("seed", range(5))
def test_root_lesson_asks_five_different_questions(seed: int) -> None:
    questions = quiz(knowledge(), seed)

    assert [q.type for q in questions] == [
        "meaning",
        "word",
        "fill_blank",
        "root_family",
        "meaning",
    ]
    assert len({identity(q) for q in questions}) == 5


@pytest.mark.parametrize("seed", range(5))
def test_exactly_one_option_is_right(seed: int) -> None:
    for question in quiz(knowledge(), seed):
        assert len(question.options) == len(set(question.options)) == 4
        assert question.options.count(question.answer) == 1


def test_wrong_options_never_share_the_root_or_meaning() -> None:
    near = [
        Entry(801, "عُلُومٌ", "sciences", "N", "علم"),
        Entry(802, "مَعْرِفَةٌ", "knowledge of things", "N", "عرف"),
        *NEARBY,
    ]
    for question in build_quiz(knowledge(), near, [], random.Random(3)):
        wrong = [option for option in question.options if option != question.answer]
        assert "عُلُومٌ" not in wrong
        if question.type == "meaning":
            assert not any(meanings_overlap(option, question.answer) for option in wrong)
        if question.gloss == "knowledge":
            assert "مَعْرِفَةٌ" not in wrong


def test_meaning_is_asked_about_a_word_inside_its_ayah() -> None:
    question = quiz(knowledge())[0]

    assert question.example is not None
    assert question.word_id in [w["word_id"] for w in question.example["words"]]
    assert question.answer == "knowledge"
    assert "1:" in question.explanation


def test_gap_answer_is_the_word_as_written_in_the_ayah() -> None:
    content = lesson(
        [word(10, "عِلْمٌ", "knowledge", [example(10, ["جَاءَ", "عِلْمٌۭ"], target=1)])]
    )
    question = next(q for q in quiz(content) if q.type == "fill_blank")

    assert question.hides_word
    assert question.answer == "عِلْمٌۭ"


@pytest.mark.parametrize("repeat", ["عِلْمٍ", "وَعِلْمٌ", "فَعِلْمٌ"])
def test_gap_skips_an_ayah_that_shows_the_answer_elsewhere(repeat: str) -> None:
    content = lesson(
        [
            word(
                10,
                "عِلْمٌ",
                "knowledge",
                [example(20, ["عِلْمٌ", "كَثِيرٌ"]), example(10, ["عِلْمٌ", repeat])],
            )
        ]
    )
    gaps = [q for q in quiz(content) if q.type == "fill_blank"]

    assert len(gaps) == 1
    assert gaps[0].word_id == 20


def test_no_gap_is_asked_when_every_ayah_shows_the_answer() -> None:
    content = lesson([word(10, "عِلْمٌ", "knowledge", [example(10, ["عِلْمٌ", "وَعِلْمٌ"])])])

    questions = quiz(content)

    assert len(questions) == 5
    assert all(q.type != "fill_blank" for q in questions)


def test_short_lesson_reviews_an_earlier_word_instead_of_repeating() -> None:
    content = lesson([word(10, "عِلْمٌ", "knowledge", [example(10, ["عِلْمٌ", "نَافِعٌ"])])])

    questions = quiz(content)

    assert len({identity(q) for q in questions}) == 5
    assert questions[-1].word_id == NEARBY[1].word_id


def test_word_group_uses_its_own_words_as_wrong_options() -> None:
    content = lesson(
        [
            word(10, "مِنْ", "from", [example(10, ["مِنْ", "بَيْتٍ"])], "P"),
            word(20, "فِي", "in", [example(20, ["فِي", "بَيْتٍ"])], "P"),
            word(30, "عَلَى", "on", [example(30, ["عَلَى", "بَيْتٍ"])], "P"),
            word(40, "إِلَى", "to", [example(40, ["إِلَى", "بَيْتٍ"])], "P"),
        ],
        root=None,
    )
    questions = quiz(content)

    assert [q.type for q in questions] == [
        "meaning",
        "word",
        "fill_blank",
        "meaning",
        "fill_blank",
    ]
    assert set(questions[0].options) == {"from", "in", "on", "to"}


def test_same_seed_gives_the_same_quiz() -> None:
    assert quiz(knowledge(), 7) == quiz(knowledge(), 7)


def test_too_few_words_raises_a_clear_error() -> None:
    with pytest.raises(VocabularyQuizError, match="wrong options"):
        build_quiz(knowledge(), NEARBY[:1], [], random.Random(1))


def test_entries_keep_the_lesson_root() -> None:
    entries = lesson_entries(knowledge())

    assert {entry.root for entry in entries} == {"علم"}
    assert letters(entries[0].text) == "علم"
