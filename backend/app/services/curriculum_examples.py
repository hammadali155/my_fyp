"""Pick corpus words that have exactly one clear answer for each concept.

A candidate is dropped whenever its tag could be disputed or its ending does
not show the rule, so that the stored corpus annotation can grade learners.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass

NOUN_TAGS = frozenset({"N", "PN", "ADJ"})
PARTICLE_TAGS = frozenset({"P", "NEG", "ACC"})
MUBTADA_TAGS = frozenset({"N", "PN", "PRON", "DEM"})
FROZEN_VERBS = frozenset({"لَّيْسَ", "لَيْسَ", "نِعْمَ", "بِئْسَ", "عَسَى", "عَسَىٰ"})
TENSES = {"PERF": "past", "IMPF": "present", "IMPV": "command"}
CASES = {"مرفوع": "raf", "منصوب": "nasb", "مجرور": "jarr"}
CASE_ENDINGS = {
    "raf": ("\u064f", "\u064c"),
    "nasb": ("\u064e", "\u064b", "\u064b\u0627"),
    "jarr": ("\u0650", "\u064d"),
}
PLURAL_OR_DUAL_END = re.compile("(\u0650ينَ|\u064fونَ|\u064eيْنِ|[\u064e\u0670]انِ|\u0670نِ)$")
HARAKAT = re.compile("[\u064b-\u0655\u0670]")
TANWIN = ("\u064b", "\u064c", "\u064d", "\u064b\u0627")
RECITATION_MARKS = re.compile("[\u06d6-\u06ed]")

BASMALA_WORDS = 4
MIN_VERSE_WORDS = 2
MAX_VERSE_WORDS = 10
MAX_OPTIONS = 4
MAX_PER_ANSWER = 20
MAX_PICK_EXAMPLES = 60


@dataclass(frozen=True)
class CorpusWord:
    id: int
    verse_id: int
    position: int
    text: str
    lemma: str | None
    pos_tag: str | None
    tense: str | None
    role: str | None
    irab: str | None
    head_position: int | None
    prefixes: frozenset[str]
    has_pronoun: bool


@dataclass(frozen=True)
class Example:
    verse_id: int
    word_id: int
    answer: str
    option_word_ids: tuple[int, ...] = ()
    context_word_id: int | None = None


Verse = list[CorpusWord]


def plain(word: CorpusWord) -> str:
    return RECITATION_MARKS.sub("", word.text)


def letters(word: CorpusWord) -> str:
    return HARAKAT.sub("", plain(word)).replace("آ", "ا")


def is_compound_particle(word: CorpusWord) -> bool:
    return letters(word).endswith(("ما", "مم"))


def matches_verse(verse: Verse, verse_text: str, first_ayah: bool = False) -> bool:
    """Check stored words against the verse text, ignoring recitation marks.

    Word texts and verse texts come from different sources. Where the words
    have lost their vowel marks, the verse must not be used for teaching. The
    text of a first ayah may open with the Basmala, which has no word rows.
    """
    tokens = RECITATION_MARKS.sub("", verse_text).split()
    words = [plain(word) for word in verse]
    if first_ayah and len(tokens) == len(words) + BASMALA_WORDS:
        tokens = tokens[BASMALA_WORDS:]
    return tokens == words


def shows_case(word: CorpusWord) -> str | None:
    """Return the case only when the written ending is its basic sign."""
    case = CASES.get(word.irab or "")
    if case is None or word.pos_tag not in NOUN_TAGS or word.has_pronoun:
        return None
    text = plain(word)
    if PLURAL_OR_DUAL_END.search(text) or not text.endswith(CASE_ENDINGS[case]):
        return None
    return case


def word_type(word: CorpusWord) -> str | None:
    if word.prefixes - {"Al+"}:
        return None
    if word.pos_tag in NOUN_TAGS and not word.has_pronoun:
        return "ism"
    if word.pos_tag == "V" and word.lemma not in FROZEN_VERBS:
        return "fil"
    if word.pos_tag in PARTICLE_TAGS and not word.has_pronoun and not is_compound_particle(word):
        return "harf"
    return None


def verb_tense(word: CorpusWord) -> str | None:
    if word.pos_tag != "V" or word.lemma in FROZEN_VERBS or "l:IMPV+" in word.prefixes:
        return None
    return TENSES.get(word.tense or "")


def _classify(verse: Verse, label: Callable[[CorpusWord], str | None]) -> list[Example]:
    found = []
    for word in verse:
        answer = label(word)
        if answer is not None:
            found.append(Example(verse[0].verse_id, word.id, answer))
    return found


def _pick(
    verse: Verse, answer: CorpusWord, context: CorpusWord, allowed: Iterable[CorpusWord]
) -> list[Example]:
    others = [word for word in allowed if word.id != answer.id][: MAX_OPTIONS - 1]
    if len(others) < 2:
        return []
    options = sorted([answer, *others], key=lambda word: word.position)
    if len({word.text for word in options}) != len(options):
        return []
    return [
        Example(
            answer.verse_id,
            answer.id,
            str(answer.id),
            tuple(word.id for word in options),
            context.id,
        )
    ]


def cases(verse: Verse) -> list[Example]:
    after_la = {
        word.position + 1
        for word in verse
        if word.pos_tag == "NEG" and letters(word).endswith("لا")
    }
    clear = [word for word in verse if word.position not in after_la]
    return _classify(clear, shows_case) if clear else []


def _at(verse: Verse, position: int | None) -> CorpusWord | None:
    return next((word for word in verse if word.position == position), None)


def nominal_sentences(verse: Verse) -> list[Example]:
    predicates = [word for word in verse if word.role == "خبر"]
    if len(predicates) != 1 or shows_case(predicates[0]) != "raf":
        return []
    khabar = predicates[0]
    mubtada = _at(verse, khabar.head_position)
    if mubtada is None or mubtada.pos_tag not in MUBTADA_TAGS:
        return []
    if mubtada.pos_tag in NOUN_TAGS and mubtada.irab != "مرفوع":
        return []
    if khabar.pos_tag == "PN" or (mubtada.pos_tag == "DEM" and "Al+" in khabar.prefixes):
        return []
    if mubtada.pos_tag in NOUN_TAGS and plain(mubtada).endswith(TANWIN):
        return []
    before = _at(verse, khabar.position - 1)
    if (
        before is not None
        and before.id != mubtada.id
        and (before.pos_tag == "PRON" or (before.pos_tag == "P" and before.has_pronoun))
    ):
        return []
    return _pick(
        verse, khabar, mubtada, [w for w in verse if w.irab != "مرفوع" and w.id != mubtada.id]
    )


def lam_jussives(verse: Verse) -> list[Example]:
    particles = [word for word in verse if word.pos_tag == "NEG" and word.lemma == "لَم"]
    jussives = [word for word in verse if word.irab == "مجزوم"]
    if len(particles) != 1 or len(jussives) != 1:
        return []
    verb, lam = jussives[0], particles[0]
    if is_compound_particle(lam):
        return []
    if verb.tense != "IMPF" or verb.head_position != lam.position:
        return []
    others = [word for word in verse if word.id != lam.id]
    return _pick(verse, verb, lam, sorted(others, key=lambda w: (w.pos_tag != "V", w.position)))


def kana_sentences(verse: Verse) -> list[Example]:
    verbs = [word for word in verse if word.pos_tag == "V" and word.lemma == "كَانَ"]
    predicates = [word for word in verse if (word.role or "").startswith("خبر ")]
    if len(verbs) != 1 or len(predicates) != 1:
        return []
    verb, khabar = verbs[0], predicates[0]
    if khabar.head_position != verb.position or shows_case(khabar) != "nasb":
        return []
    return _pick(
        verse, khabar, verb, [w for w in verse if w.irab != "منصوب" and w.id != verb.id]
    )


SELECTORS: dict[str, Callable[[Verse], list[Example]]] = {
    "word-types": lambda verse: _classify(verse, word_type),
    "verb-tenses": lambda verse: _classify(verse, verb_tense),
    "case-endings": cases,
    "nominal-sentence": nominal_sentences,
    "lam-jussive": lam_jussives,
    "kana": kana_sentences,
}


def select_examples(
    slug: str, verses: Iterable[Verse], difficulty: dict[int, float]
) -> list[Example]:
    """Return the easiest unambiguous examples, balanced across the answers."""
    groups: dict[str, list[Example]] = defaultdict(list)
    texts: dict[int, str] = {}
    for verse in verses:
        texts.update({word.id: word.text for word in verse})
        if not MIN_VERSE_WORDS <= len(verse) <= MAX_VERSE_WORDS:
            continue
        for example in SELECTORS[slug](verse):
            groups["pick" if example.option_word_ids else example.answer].append(example)

    chosen: list[Example] = []
    for key in sorted(groups):
        limit = MAX_PICK_EXAMPLES if key == "pick" else MAX_PER_ANSWER
        used: set[int] = set()
        used_texts: set[str] = set()
        ranked = sorted(groups[key], key=lambda e: (difficulty[e.verse_id], e.verse_id, e.word_id))
        for example in ranked:
            if len(used) == limit:
                break
            text = texts[example.word_id]
            if example.verse_id not in used and text not in used_texts:
                used.add(example.verse_id)
                used_texts.add(text)
                chosen.append(example)
    return chosen
