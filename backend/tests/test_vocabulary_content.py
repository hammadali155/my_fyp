from __future__ import annotations

import pytest

from app.services.vocabulary_content import (
    AyahInfo,
    LessonToken,
    choose_group_words,
    choose_words,
    clean_gloss,
    describe,
    meanings,
    meanings_overlap,
    spaced_root,
    words_json,
)


def token(word_id: int, text: str = "كَتَبَ", **values) -> LessonToken:
    defaults = {
        "verse_id": word_id, "position": 1, "lemma": "كَتَبَ", "root": "كتب", "pos_tag": "V",
        "tense": "PERF", "form": "_", "gloss": "he wrote", "prefixed": False, "suffixed": False,
    }
    return LessonToken(word_id=word_id, text=text, **{**defaults, **values})


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("they say,", "they say"),
        ('the wrongdoers."', "the wrongdoers"),
        ("(is) All-Knowing.", "All-Knowing"),
        ("(of) [the] unseen", "unseen"),
        ("(are)", "are"),
        (None, ""),
    ],
)
def test_gloss_is_cleaned(raw, expected):
    assert clean_gloss(raw) == expected


def test_meaning_is_the_most_common_one_not_the_first():
    assert meanings(["they say", *["they said"] * 9, "said"]) == ["they said"]


def test_second_meaning_needs_to_be_common_and_different():
    assert meanings(["from"] * 6 + ["of"] * 4) == ["from", "of"]
    assert meanings(["he said"] * 6 + ["said"] * 4) == ["he said"]
    assert meanings(["the earth"] * 9 + ["the land"]) == ["the earth"]


def test_names_keep_their_capital_letter():
    assert meanings(["Allah", "Allah", "allah"]) == ["Allah"]


def test_overlapping_meanings_are_detected():
    assert meanings_overlap("the believers", "believing")
    assert meanings_overlap("the people", "people")
    assert not meanings_overlap("the book", "the day")
    assert not meanings_overlap("from", "in")


def test_words_differ_in_meaning_and_start_with_the_most_frequent():
    tokens = [token(i) for i in range(1, 6)]
    tokens += [token(i, "كَتَبَا", gloss="he wrote") for i in range(6, 9)]
    tokens += [token(i, "كَتَبُوا", gloss="they wrote") for i in range(9, 11)]
    tokens += [token(i, "كِتَابٌ", lemma="كِتَاب", pos_tag="N", gloss="a book") for i in range(11, 14)]
    tokens += [token(i, "كِتَابٍ", lemma="كِتَاب", pos_tag="N", gloss="the book") for i in (14, 15)]
    tokens += [token(16, "مَكْتَب", lemma="مَكْتَب", pos_tag="N", gloss="an office")]
    assert [(w.text, w.gloss) for w in choose_words(tokens)] == [
        ("كَتَبَ", "he wrote"), ("كَتَبُوا", "they wrote"), ("كِتَابٌ", "a book"),
    ]


def test_forms_without_attached_particles_are_preferred():
    tokens = [token(i, "وَكَتَبَ", prefixed=True) for i in range(1, 9)] + [token(9), token(10)]
    assert choose_words(tokens)[0].text == "كَتَبَ"


def noun(word_id: int, text: str, gloss: str, **values) -> LessonToken:
    return token(word_id, text, lemma="يَد", pos_tag="N", tense=None, gloss=gloss, **values)


def test_case_endings_of_a_noun_are_one_word():
    tokens = [noun(i, "يَدٌ", "a hand") for i in range(1, 5)]
    tokens += [noun(i, "ٱلْيَدِ", "the hand") for i in range(5, 8)]
    assert [w.text for w in choose_words(tokens)] == ["يَدٌ"]


def test_forms_that_differ_only_in_marks_are_one_word():
    tokens = [token(i, "كَتَبُوا۟", gloss="they wrote") for i in range(1, 5)]
    tokens += [token(i, "كَتَبُوٓا۟", gloss="they write") for i in range(5, 8)]
    assert [w.text for w in choose_words(tokens)] == ["كَتَبُوا۟"]


def test_word_that_nearly_always_has_a_pronoun_is_shown_with_it():
    tokens = [noun(1, "يَدَىْ", "before")]
    tokens += [noun(i, "أَيْدِيهِمْ", "their hands", suffixed=True) for i in range(2, 12)]
    assert choose_words(tokens)[0].gloss == "their hands"


def test_group_lesson_takes_one_word_from_every_member():
    first = [token(i, "مِن", lemma="مِن", pos_tag="P", gloss="From") for i in range(1, 6)]
    first += [token(i, "مِّن", lemma="مِن", pos_tag="P", gloss="of") for i in range(6, 9)]
    second = [token(i, "عَن", lemma="عَن", pos_tag="P", gloss="about") for i in range(9, 11)]
    assert [(w.text, w.gloss) for w in choose_group_words([first, second, []])] == [
        ("مِن", "from / of"), ("عَن", "about"),
    ]


def test_leading_pronoun_is_written_small():
    assert meanings(["He said", "He said"]) == ["he said"]
    assert meanings(["Lord"]) == ["Lord"]


def ayah(verse_id: int, words: list[LessonToken], rarity: float = 0.1) -> AyahInfo:
    return AyahInfo(1, verse_id, " ".join(w.text for w in words), "x", tuple(words), rarity)


def test_examples_use_the_taught_meaning_and_are_not_repeated():
    filler = [token(90, "فِى"), token(91, "بَيْتٍ")]
    right, other = token(1), token(2, gloss="he prescribed")
    repeated = token(3)
    ayat = {
        1: ayah(1, [right, *filler]),
        2: ayah(2, [other, *filler, token(92, "هُنَا")]),
        3: ayah(3, [repeated, *filler]),
    }
    many = [token(i, verse_id=50 + i) for i in range(10, 18)]
    (word,) = words_json(choose_words([right, other, repeated, *many]), ayat)
    assert [e["ayah_number"] for e in word["examples"]] == [1]
    assert word["examples"][0]["word_id"] == 1


def test_description_and_root_display():
    assert describe(token(1)) == "Verb, past"
    assert describe(token(1, tense="IMPF", form="(IV)")) == "Verb, present, Form IV"
    assert spaced_root("امن") == "أ م ن"
