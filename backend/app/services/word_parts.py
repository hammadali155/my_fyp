"""Read the parts of every Quran word, and its unwritten words, from the treebank."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from app.services.word_texts import HAMZA_ABOVE, MARKS, TATWEEL, skeleton

EMPTY = frozenset({"", "_", "ـ"})
ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII")
HIDDEN = "hidden"
SPOKEN = frozenset("\u064b\u064c\u064d\u064e\u064f\u0650\u0652")


@dataclass(frozen=True)
class Part:
    """One written part of a word, or a word the sentence implies but does not write.

    ``token`` and ``head`` count inside ``sentence``. A hidden part carries the
    position of the word it follows.
    """

    surah: int
    ayah: int
    position: int
    part: int
    sentence: int
    token: int
    head: int
    kind: str
    text: str
    pos: str
    role: str | None = None
    relation: str | None = None
    case: str | None = None
    mood: str | None = None
    indefinite: bool = False
    derived: str | None = None
    form: int | None = None
    tense: str | None = None
    voice: str | None = None
    person: str | None = None
    gender: str | None = None
    number: str | None = None
    group: str | None = None
    phrase: str | None = None


def _value(raw: str | None) -> str | None:
    return None if raw is None or raw.strip() in EMPTY else raw.strip()


def _form(raw: str | None, pos: str, derived: str | None) -> int | None:
    """Read "(IV)"; the corpus leaves Form I unmarked on verbs and participles."""
    name = (raw or "").strip("()")
    if name in ROMAN:
        return ROMAN.index(name) + 1
    return 1 if pos == "V" or derived in ("ACT_PCPL", "PASS_PCPL") else None


def letters_of(text: str) -> list[str]:
    """Split text into letters with their marks; a hamza or yeh on a line is a letter."""
    found: list[str] = []
    for index, char in enumerate(text):
        seated = char == TATWEEL and (
            text[index + 1 : index + 2] in SPOKEN
            or (index + 1 < len(text) and not MARKS.match(text[index + 1]))
            or HAMZA_ABOVE in text[index + 1 : index + 4]
        )
        if found and not seated and (MARKS.match(char) or char.isspace()):
            found[-1] += char
        else:
            found.append(char)
    return found


def split_word(word: str, parts: Sequence[str]) -> list[str] | None:
    """Cut a verified word into parts with the same letters, or None if they differ.

    The corpus writes an unwritten "my" as a lone stroke; that part stays empty.
    """
    counts = [0 if part == TATWEEL else len(letters_of(part)) for part in parts]
    letters = letters_of(word)
    if sum(counts) != len(letters) or skeleton(word) != skeleton("".join(parts)):
        return None
    cut: list[str] = []
    start = 0
    for count in counts:
        cut.append("".join(letters[start : start + count]))
        start += count
    return cut


def read_parts(
    rows: Sequence[dict[str, str]],
    texts: dict[tuple[int, int, int], str],
    forms: dict[tuple[int, int, int], int] | None = None,
) -> list[Part]:
    """Turn raw treebank rows into parts spelled as in the verified word texts.

    The treebank's own spelling lacks vowels in many surahs, so it is never used.
    When a word cannot be cut, its stem carries the whole word.

    ``forms`` gives the verb form of words where the treebank left it out.
    """
    written: dict[tuple[int, int, int], list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        if row["word_id"] != "0":
            written[_place(row)].append(row)
    spelled: dict[int, str] = {}
    for place, group in written.items():
        word = texts.get(place, "")
        cut = [word] if len(group) == 1 and word else split_word(
            word, [row["uthmani_token"] for row in group]
        )
        if cut is None:
            stem = next((i for i, row in enumerate(group) if row["segment"] == "STEM"), 0)
            cut = [word if index == stem else "" for index in range(len(group))]
        for row, text in zip(group, cut, strict=True):
            spelled[id(row)] = text

    parts: list[Part] = []
    last: dict[tuple[int, int], int] = {}
    hidden: dict[tuple[int, int, int], int] = defaultdict(int)
    for row in rows:
        surah, ayah, position = _place(row)
        is_hidden = position == 0
        if is_hidden:
            position = last.get((surah, ayah), 1)
            hidden[(surah, ayah, position)] += 1
        last[(surah, ayah)] = position
        derived = _value(row["derived_nouns"])
        form = _form(row["verb_form"], row["pos"], derived)
        if forms and form == 1 and row["segment"] == "STEM":
            form = forms.get((surah, ayah, position), form)
        parts.append(
            Part(
                surah=surah,
                ayah=ayah,
                position=position,
                part=100 + hidden[(surah, ayah, position)] if is_hidden else int(row["tok_id"]),
                sentence=int(row["sentence_id"]),
                token=int(row["token_id"]),
                head=int(row["ref_token_id"]),
                kind=HIDDEN if is_hidden else row["segment"].lower(),
                text=row["uthmani_token"].strip("()") if is_hidden else spelled[id(row)],
                pos=row["pos"],
                role=_value(row["rel_label_ar"]),
                relation=_value(row["rel_label"]),
                case=_value(row["nominal_case"]),
                mood=(_value(row["verb_mood"]) or "").removeprefix("MOOD:") or None,
                indefinite=row["nominal_state"] == "INDEF",
                derived=derived,
                form=form,
                tense=_value(row["verb_aspect"]),
                voice=_value(row["verb_voice"]),
                person=_value(row["person"]),
                gender=_value(row["gender"]),
                number=_value(row["number"]),
                group=(_value(row["special_group"]) or "").removeprefix("SP:") or None,
                phrase=None if row["constituent_label"] in ("_", "-") else row["constituent_label"],
            )
        )
    return parts


def _place(row: dict[str, str]) -> tuple[int, int, int]:
    return int(row["chapter_id"]), int(row["verse_id"]), int(row["word_id"])
