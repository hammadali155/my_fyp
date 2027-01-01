"""Choose the words, meanings and ayat of a vocabulary lesson from the corpus."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from app.db.pos_labels import POS_LABELS

MAX_WORDS = 6
MAX_FORMS_OF_MAIN_LEMMA = 3
MIN_LEMMA_COUNT = 3
MIN_FORM_COUNT = 2
FREE_SHARE = 0.2
SECOND_MEANING_SHARE = 0.25
MIN_EXAMPLES = 6
MAX_EXAMPLES_PER_WORD = 3
EXAMPLE_LENGTH = range(3, 11)
LONG_EXAMPLE_LENGTH = range(2, 21)
LAST_RESORT_LENGTH = range(2, 65)

BRACKETED = re.compile(r"\([^)]*\)|\[[^\]]*\]")
NOT_A_WORD = re.compile(r"[^\w\s'-]")
VOWEL_MARKS = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
RECITATION_MARKS = re.compile("[\u06d6-\u06db\u06de\u06e9]")
TENSES = {"PERF": "past", "IMPF": "present", "IMPV": "command"}
PRONOUNS = frozenset({"i", "he", "she", "it", "they", "you", "we"})
COMMON_WORDS = frozenset(
    {
        "a", "an", "the", "of", "to", "in", "on", "at", "by", "for", "from", "and", "or", "is",
        "are", "was", "were", "be", "been", "being", "am", "will", "would", "shall", "should",
        "may", "might", "can", "could", "do", "does", "did", "has", "have", "had", "he", "she",
        "it", "they", "you", "we", "i", "him", "her", "them", "us", "me", "his", "their",
        "your", "our", "my", "its", "who", "whom", "which", "that", "this", "these", "those",
        "not", "no", "any", "all", "so", "o", "then", "when", "if", "as", "with", "than",
        "what", "there", "one",
    }
)


@dataclass(frozen=True)
class LessonToken:
    word_id: int
    verse_id: int
    position: int
    text: str
    lemma: str | None
    root: str | None
    pos_tag: str | None
    tense: str | None
    form: str | None
    gloss: str | None
    prefixed: bool
    suffixed: bool


@dataclass(frozen=True)
class AyahInfo:
    surah_number: int
    ayah_number: int
    text_uthmani: str
    translation_en: str | None
    tokens: tuple[LessonToken, ...]
    rarity: float


def same_text(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def clean_gloss(raw: str | None) -> str:
    """Strip notes in brackets and punctuation from a word-by-word gloss."""
    if not raw:
        return ""
    for source in (BRACKETED.sub(" ", raw), raw):
        text = " ".join(NOT_A_WORD.sub(" ", source).split()).strip("'- ")
        if text:
            return text
    return ""


def key_terms(gloss: str) -> frozenset[str]:
    """Return the meaning-bearing terms, or every term for a function word."""
    terms = re.findall(r"[a-z']+", gloss.lower())
    content = {term[:5] for term in terms if term not in COMMON_WORDS}
    return frozenset(content or terms)


def meanings_overlap(first: str, second: str) -> bool:
    return bool(key_terms(first) & key_terms(second))


def _written(gloss: str) -> str:
    first, _, rest = gloss.partition(" ")
    return f"{first.lower()} {rest}".strip() if first.lower() in PRONOUNS - {"i"} else gloss


def small_letters(gloss: str) -> str:
    """Lower-case a function word's gloss, keeping the pronoun I."""
    return re.sub(r"\bi\b", "I", gloss.lower())


def meanings(glosses: Iterable[str]) -> list[str]:
    """Return the usual meaning, and a second one when it is also common."""
    spellings: dict[str, Counter[str]] = defaultdict(Counter)
    for gloss in glosses:
        if gloss:
            spellings[gloss.lower()][_written(gloss)] += 1
    if not spellings:
        return []
    counts = {key: sum(found.values()) for key, found in spellings.items()}
    ranked = sorted(counts, key=lambda key: (-counts[key], len(key), key))
    written = [
        min(spellings[key], key=lambda text: (-spellings[key][text], text)) for key in ranked
    ]
    total = sum(counts.values())
    for key, text in zip(ranked[1:], written[1:], strict=True):
        if counts[key] / total < SECOND_MEANING_SHARE:
            break
        if not meanings_overlap(written[0], text):
            return [written[0], text]
    return [written[0]]


def describe(token: LessonToken) -> str:
    parts = [POS_LABELS.get(token.pos_tag or "", "Word")]
    if token.pos_tag == "V":
        if token.tense in TENSES:
            parts.append(TENSES[token.tense])
        if token.form and token.form.startswith("("):
            parts.append(f"Form {token.form.strip('()')}")
    return ", ".join(parts)


@dataclass
class WordChoice:
    text: str
    lemma: str | None
    tokens: list[LessonToken]
    meanings: list[str]

    @property
    def gloss(self) -> str:
        return " / ".join(self.meanings)


def _surfaces(tokens: Iterable[LessonToken]) -> list[WordChoice]:
    groups: dict[str, list[LessonToken]] = defaultdict(list)
    for token in tokens:
        groups[RECITATION_MARKS.sub("", token.text)].append(token)
    choices = [
        WordChoice(text, items[0].lemma, items, meanings(clean_gloss(t.gloss) for t in items))
        for text, items in groups.items()
    ]
    usable = [choice for choice in choices if choice.meanings]
    return sorted(usable, key=lambda choice: (-len(choice.tokens), choice.text))


def letters(text: str) -> str:
    """Return a word without its vowel marks."""
    return VOWEL_MARKS.sub("", text)


def _usable_forms(tokens: Sequence[LessonToken]) -> list[WordChoice]:
    """Prefer bare words, unless the word nearly always carries a pronoun."""
    plain = [token for token in tokens if not token.prefixed]
    free = [token for token in plain if not token.suffixed]
    if len(free) >= FREE_SHARE * len(plain):
        return _surfaces(free) or _surfaces(plain)
    return _surfaces(plain)


def _is_repeat(form: WordChoice, chosen: Sequence[WordChoice]) -> bool:
    for other in chosen:
        if form.gloss.lower() == other.gloss.lower() or letters(form.text) == letters(other.text):
            return True
        same_noun = form.lemma == other.lemma and form.tokens[0].pos_tag != "V"
        if same_noun and meanings_overlap(form.gloss, other.gloss):
            return True
    return False


def choose_words(tokens: Sequence[LessonToken]) -> list[WordChoice]:
    """Pick distinct words: the main lemma's common forms, then its relatives."""
    by_lemma: dict[str, list[LessonToken]] = defaultdict(list)
    for token in tokens:
        by_lemma[token.lemma or token.text].append(token)
    lemmas = sorted(by_lemma, key=lambda lemma: (-len(by_lemma[lemma]), lemma))

    chosen: list[WordChoice] = []
    for index, lemma in enumerate(lemmas):
        if index and (len(chosen) >= MAX_WORDS or len(by_lemma[lemma]) < MIN_LEMMA_COUNT):
            break
        limit = 1 if index else MAX_FORMS_OF_MAIN_LEMMA
        taken = 0
        forms = _usable_forms(by_lemma[lemma])
        if not forms and not chosen:
            forms = _surfaces(by_lemma[lemma])
        for form in forms:
            if taken == limit or len(chosen) == MAX_WORDS:
                break
            if (index or taken) and len(form.tokens) < MIN_FORM_COUNT:
                break
            if not _is_repeat(form, chosen):
                chosen.append(form)
                taken += 1
    return chosen


def choose_group_words(
    members: Sequence[Sequence[LessonToken]], extra_forms: bool = False
) -> list[WordChoice]:
    """Pick one word per member, then other forms with a different meaning."""
    chosen: list[WordChoice] = []
    spare: list[WordChoice] = []
    for tokens in members:
        forms = _usable_forms(tokens)
        if not forms:
            continue
        spelling = letters(forms[0].text)
        same = [t for form in forms if letters(form.text) == spelling for t in form.tokens]
        glosses = [small_letters(clean_gloss(token.gloss)) for token in same]
        chosen.append(WordChoice(forms[0].text, forms[0].lemma, same, meanings(glosses)))
        spare += [form for form in forms[1:] if len(form.tokens) >= MIN_LEMMA_COUNT]
    for form in sorted(spare, key=lambda item: -len(item.tokens)):
        if not extra_forms or len(chosen) >= MAX_WORDS:
            break
        form.meanings = [small_letters(meaning) for meaning in form.meanings]
        overlaps = any(meanings_overlap(form.gloss, other.gloss) for other in chosen)
        if not overlaps and not _is_repeat(form, chosen):
            chosen.append(form)
    return sorted(chosen, key=lambda choice: -len(choice.tokens))


def _example_rank(ayah: AyahInfo) -> tuple[int, float, int, int, int]:
    size = len(ayah.tokens)
    return (
        0 if size in EXAMPLE_LENGTH else 1 if size in LONG_EXAMPLE_LENGTH else 2,
        round(ayah.rarity, 2),
        size,
        ayah.surah_number,
        ayah.ayah_number,
    )


def _examples(
    choice: WordChoice, ayat: dict[int, AyahInfo], used: set[str]
) -> list[tuple[LessonToken, AyahInfo]]:
    found: list[tuple[LessonToken, AyahInfo]] = []
    seen: set[int] = set()
    wanted = {meaning.lower() for meaning in choice.meanings}
    for token in choice.tokens:
        ayah = ayat.get(token.verse_id)
        if ayah is None or token.verse_id in seen or len(ayah.tokens) not in LAST_RESORT_LENGTH:
            continue
        if clean_gloss(token.gloss).lower() not in wanted:
            continue
        if sum(t.text == token.text for t in ayah.tokens) != 1:
            continue
        seen.add(token.verse_id)
        found.append((token, ayah))
    found.sort(key=lambda item: (item[0].text != choice.text, *_example_rank(item[1])))
    fresh: list[tuple[LessonToken, AyahInfo]] = []
    for token, ayah in found:
        if ayah.text_uthmani in used:
            continue
        used.add(ayah.text_uthmani)
        fresh.append((token, ayah))
        if len(fresh) == MAX_EXAMPLES_PER_WORD:
            break
    return fresh


def ayah_json(token: LessonToken, ayah: AyahInfo) -> dict[str, Any]:
    return {
        "word_id": token.word_id,
        "verse_id": token.verse_id,
        "meaning": clean_gloss(token.gloss),
        "surah_number": ayah.surah_number,
        "ayah_number": ayah.ayah_number,
        "text_uthmani": ayah.text_uthmani,
        "translation_en": ayah.translation_en,
        "words": [{"word_id": t.word_id, "text_uthmani": t.text} for t in ayah.tokens],
    }


def words_json(choices: Sequence[WordChoice], ayat: dict[int, AyahInfo]) -> list[dict[str, Any]]:
    """Describe each word with real ayat; words without an example are dropped."""
    used: set[str] = set()
    pool = [(choice, _examples(choice, ayat, used)) for choice in choices]
    pool = [(choice, examples) for choice, examples in pool if examples]
    kept = [1] * len(pool)
    while sum(kept) < MIN_EXAMPLES and any(
        kept[i] < len(examples) for i, (_, examples) in enumerate(pool)
    ):
        for i, (_, examples) in enumerate(pool):
            if kept[i] < len(examples) and sum(kept) < MIN_EXAMPLES:
                kept[i] += 1
    result = []
    for (choice, examples), count in zip(pool, kept, strict=True):
        token = examples[0][0]
        result.append(
            {
                "word_id": token.word_id,
                "text_uthmani": choice.text,
                "gloss": choice.gloss,
                "lemma": choice.lemma,
                "pos_tag": token.pos_tag,
                "description": describe(token),
                "count": len(choice.tokens),
                "examples": [ayah_json(*example) for example in examples[:count]],
            }
        )
    return result


def spaced_root(root: str) -> str:
    """Write a corpus root for display; its bare alif always stands for hamza."""
    return " ".join(root.replace(" ", "").replace("ا", "أ"))
