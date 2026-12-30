from __future__ import annotations

import pytest

from app.db.curriculum import CONCEPTS, SURAH_GOALS
from app.services.curriculum_examples import (
    SELECTORS,
    CorpusWord,
    kana_sentences,
    lam_jussives,
    matches_verse,
    nominal_sentences,
    select_examples,
    shows_case,
    verb_tense,
    word_type,
)
from app.services.mastery import P_INITIAL, is_mastered, update_mastery


def word(position: int = 1, text: str = "كِتَابٌ", **values) -> CorpusWord:
    defaults = {
        "id": position, "verse_id": 1, "lemma": None, "pos_tag": "N", "tense": None,
        "role": None, "irab": None, "head_position": None,
        "prefixes": frozenset(), "has_pronoun": False,
    }
    return CorpusWord(position=position, text=text, **{**defaults, **values})


def test_mastery_rises_when_correct_and_falls_when_wrong():
    up = update_mastery(P_INITIAL, True, 4)
    assert up > P_INITIAL
    assert update_mastery(0.9, False, 4) < 0.9


def test_guessing_among_fewer_options_is_weaker_evidence():
    assert update_mastery(0.5, True, 2) < update_mastery(0.5, True, 4)


def test_mastery_needs_five_attempts():
    score = P_INITIAL
    for _ in range(5):
        score = update_mastery(score, True, 3)
    assert is_mastered(score, 5)
    assert not is_mastered(0.99, 4)


def test_concept_graph_is_ordered_and_goals_exist():
    seen: set[str] = set()
    for concept in CONCEPTS:
        assert set(concept.requires) <= seen
        assert concept.slug in SELECTORS
        seen.add(concept.slug)
    assert all(set(slugs) <= seen for slugs in SURAH_GOALS.values())


@pytest.mark.parametrize(
    ("text", "irab", "expected"),
    [
        ("كِتَابٌ", "مرفوع", "raf"),
        ("كِتَابًا", "منصوب", "nasb"),
        ("كِتَابٍ", "مجرور", "jarr"),
        ("مُسْلِمِينَ", "منصوب", None),
        ("هُدًى", "مرفوع", None),
        ("مَسَاجِدَ", "مجرور", None),
    ],
)
def test_case_is_used_only_when_the_ending_shows_it(text, irab, expected):
    assert shows_case(word(text=text, irab=irab)) == expected


def test_words_with_attached_particles_are_not_classified():
    assert word_type(word(prefixes=frozenset({"Al+"}))) == "ism"
    assert word_type(word(prefixes=frozenset({"bi+"}))) is None
    assert word_type(word(pos_tag="P", has_pronoun=True)) is None
    assert word_type(word(text="مَآ", pos_tag="NEG", lemma="مَا")) is None
    assert word_type(word(has_pronoun=True)) is None


def test_command_with_lam_is_not_a_tense_example():
    assert verb_tense(word(pos_tag="V", tense="IMPF")) == "present"
    assert verb_tense(word(pos_tag="V", tense="IMPF", prefixes=frozenset({"l:IMPV+"}))) is None


def nominal(**khabar) -> list[CorpusWord]:
    return [
        word(1, "ٱلْكِتَابُ", irab="مرفوع"),
        word(2, "نَافِعٌ", role="خبر", irab="مرفوع", head_position=1, **khabar),
        word(3, "فِى", pos_tag="P"),
        word(4, "ٱلْبَيْتِ", irab="مجرور"),
    ]


def test_khabar_question_leaves_out_other_nominatives():
    verse = [*nominal(), word(5, "كَبِيرٌ", role="بدل", irab="مرفوع")]
    (example,) = nominal_sentences(verse)
    assert example.answer == "2"
    assert example.context_word_id == 1
    assert 5 not in example.option_word_ids
    assert 1 not in example.option_word_ids


def test_verse_with_two_khabars_is_skipped():
    second = word(5, "كَبِيرٌ", role="خبر", irab="مرفوع", head_position=1)
    assert nominal_sentences([*nominal(), second]) == []


def test_disputed_khabars_are_skipped():
    demonstrative = nominal(prefixes=frozenset({"Al+"}))
    demonstrative[0] = word(1, "ذَٰلِكَ", pos_tag="DEM")
    assert nominal_sentences(demonstrative) == []
    assert nominal_sentences(nominal(pos_tag="PN")) == []


def test_words_must_match_the_verified_verse_text():
    verse = [word(1, "كِتَابٌ"), word(2, "قَلَمٌ")]
    assert matches_verse(verse, "كِتَابٌ ۖ قَلَمٌ")
    assert not matches_verse([word(1, "كتابٌ"), word(2, "قَلَمٌ")], "كِتَابٌ قَلَمٌ")
    assert not matches_verse(verse[:1], "كِتَابٌ قَلَمٌ")
    opened = "أ ب ج د كِتَابٌ قَلَمٌ"
    assert matches_verse(verse, opened, first_ayah=True)
    assert not matches_verse(verse, opened)


def test_the_same_word_is_not_repeated_across_verses():
    verses = [
        [word(1, "كِتَابٌ", id=n, verse_id=n), word(2, "فِى", id=n + 50, verse_id=n, pos_tag="X")]
        for n in range(1, 5)
    ]
    chosen = select_examples("word-types", verses, dict.fromkeys(range(1, 5), 0.1))
    assert len(chosen) == 1


def test_lam_question_needs_a_single_jussive_headed_by_lam():
    lam = word(1, "لَمْ", pos_tag="NEG", lemma="لَم")
    verb = word(2, "يَكْتُبْ", pos_tag="V", tense="IMPF", irab="مجزوم", head_position=1)
    rest = [word(3, "زَيْدٌ"), word(4, "كِتَابًا")]
    (example,) = lam_jussives([lam, verb, *rest])
    assert example.answer == "2"
    assert lam_jussives([lam, verb, *rest, word(5, "يَذْهَبْ", pos_tag="V", irab="مجزوم")]) == []


def test_kana_question_leaves_out_other_accusatives():
    verse = [
        word(1, "كَانَ", pos_tag="V", tense="PERF", lemma="كَانَ"),
        word(2, "ٱلْوَلَدُ", irab="مرفوع"),
        word(3, "صَغِيرًا", role="خبر كان", irab="منصوب", head_position=1),
        word(4, "جِدًّا", irab="منصوب"),
        word(5, "فِى", pos_tag="P"),
    ]
    (example,) = kana_sentences(verse)
    assert example.answer == "3"
    assert example.option_word_ids == (2, 3, 5)


def test_selection_prefers_easy_verses_and_one_word_per_verse():
    hard = [word(1, "كِتَابٌ"), word(2, "قَلَمٌ")]
    easy = [
        word(1, "بَابٌ", id=11, verse_id=2), word(2, "نُورٌ", id=12, verse_id=2)
    ]
    chosen = select_examples("word-types", [hard, easy], {1: 0.9, 2: 0.1})
    assert [(e.verse_id, e.word_id) for e in chosen] == [(2, 11), (1, 1)]


def test_lamma_and_compound_particles_are_skipped():
    assert word_type(word(text="مِمَّا", pos_tag="P", lemma="مِن")) is None
    assert word_type(word(text="مِن", pos_tag="P", lemma="مِن")) == "harf"
    lamma = word(1, "لَمَّا", pos_tag="NEG", lemma="لَم")
    verb = word(2, "يَكْتُبْ", pos_tag="V", tense="IMPF", irab="مجزوم", head_position=1)
    assert lam_jussives([lamma, verb, word(3, "زَيْدٌ"), word(4, "كِتَابًا")]) == []


def test_noun_after_absolute_la_is_not_a_nasb_example():
    verse = [word(1, "لَا", pos_tag="NEG"), word(2, "رَجُلَ", irab="منصوب")]
    assert SELECTORS["case-endings"](verse) == []


def test_khabar_that_may_belong_to_an_inner_sentence_is_skipped():
    indefinite = nominal()
    indefinite[0] = word(1, "وَلَدٌ", irab="مرفوع")
    assert nominal_sentences(indefinite) == []
    for tag, has_pronoun in (("P", True), ("PRON", False)):
        verse = nominal()
        khabar = word(3, "نَافِعٌ", role="خبر", irab="مرفوع", head_position=1)
        middle = word(2, "هُوَ", pos_tag=tag, has_pronoun=has_pronoun)
        rest = [word(4, "فِى", pos_tag="P"), word(5, "ٱلْبَيْتِ", irab="مجرور")]
        assert nominal_sentences([verse[0], middle, khabar, *rest]) == []
