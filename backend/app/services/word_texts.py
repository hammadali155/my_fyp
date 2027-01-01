"""Restore single-word texts from the verified Tanzil verse text.

The treebank file lacks fatha, kasra and shadda for surahs 9-58. A word is
restored only when its letters line up with the verse and the independent
Quranic Arabic Corpus spelling has the same vowels. Text is always copied from
the verse, never composed.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

BASMALA_WORDS = 4
MAX_TOKENS_PER_WORD = 2

PAUSE_MARKS = re.compile("[\u06d6-\u06db\u06de\u06e9]")
MARKS = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
LOOSE_LETTERS = re.compile("[إأآٱاءئؤىئ\\s]")
VOWELS = frozenset("\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0670")
HAMZAS = frozenset("ءأإؤئ")
HAMZA_ABOVE = "\u0654"
TATWEEL = "\u0640"
SMALL_YEHS = frozenset("\u06e6\u06e7")
DAGGER_ALIF = "\u0670"

BUCKWALTER = dict(
    zip(
        "'><&}AbptvjHxd*rzs$SDTZEgfqklmnhwYyFNKaui~o`{^#_.",
        "ءأإؤئابةتثجحخدذرزسشصضطظعغفقكلمنهوىي"
        "\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0670ٱ\u0653\u0654\u0640\u06e7",
        strict=True,
    )
)


def _skeleton(text: str) -> str:
    return LOOSE_LETTERS.sub("", MARKS.sub("", text))


def _units(text: str) -> list[tuple[str, frozenset[str]]]:
    """Split into (letter, vowels) in one notation.

    Every hamza is written the same way, a small high yeh counts as a letter,
    and a silent seat under a dagger alif is folded into the letter before it.
    """
    units: list[tuple[str, set[str]]] = []
    carried: set[str] = set()
    on_tatweel = False
    for char in text.replace("آ", "ا"):
        if char == TATWEEL:
            on_tatweel, carried = True, set()
        elif char == HAMZA_ABOVE or char in SMALL_YEHS:
            units.append(("ء" if char == HAMZA_ABOVE else "small yeh", set(carried)))
            on_tatweel, carried = False, set()
        elif char in VOWELS:
            if on_tatweel:
                carried.add(char)
            elif units:
                units[-1][1].add(char)
        elif "ء" <= char <= "ي" or char == "ٱ":
            on_tatweel = False
            units.append(("ء" if char in HAMZAS else char, set()))
    folded: list[tuple[str, set[str]]] = []
    for letter, vowels in units:
        if letter == "ى" and vowels == {DAGGER_ALIF} and folded:
            folded[-1][1].add(DAGGER_ALIF)
        else:
            folded.append((letter, vowels))
    return [(letter, frozenset(vowels)) for letter, vowels in folded]


def same_vowels(text: str, segment_forms: Sequence[str]) -> bool:
    form = "".join(BUCKWALTER.get(char, char) for char in "".join(segment_forms))
    return _units(text) == _units(form)


def verse_tokens(verse_text: str, word_count: int, first_ayah: bool) -> list[str]:
    """Split a verse into its words, without pause signs or an opening Basmala."""
    tokens = [token for token in PAUSE_MARKS.sub("", verse_text).split() if MARKS.sub("", token)]
    opening = tokens[:BASMALA_WORDS]
    is_basmala = [_skeleton(token) for token in opening] == ["بسم", "لله", "لرحمن", "لرحيم"]
    if first_ayah and len(tokens) > word_count and is_basmala:
        return tokens[BASMALA_WORDS:]
    return tokens


def align_words(
    verse_text: str, words: Sequence[str], first_ayah: bool = False
) -> list[str] | None:
    """Return the verse's own spelling of each word, or None if they differ."""
    tokens = verse_tokens(verse_text, len(words), first_ayah)
    aligned: list[str] = []
    start = 0
    for word in words:
        for size in range(1, MAX_TOKENS_PER_WORD + 1):
            candidate = " ".join(tokens[start : start + size])
            if candidate and _skeleton(candidate) == _skeleton(word):
                aligned.append(candidate)
                start += size
                break
        else:
            return None
    return aligned if start == len(tokens) else None


def verified_texts(
    verse_text: str,
    words: Sequence[tuple[str, Sequence[str]]],
    first_ayah: bool = False,
) -> list[str | None]:
    """Return each word's verse spelling where the second source confirms it."""
    aligned = align_words(verse_text, [text for text, _ in words], first_ayah)
    if aligned is None:
        tokens = verse_tokens(verse_text, len(words), first_ayah)
        if len(tokens) != len(words) or not all(
            same_vowels(token, forms) for token, (_, forms) in zip(tokens, words, strict=True)
        ):
            return [None] * len(words)
        aligned = tokens
    return [
        text if same_vowels(text, forms) else None
        for text, (_, forms) in zip(aligned, words, strict=True)
    ]
