"""Build a lesson quiz from the words and ayat the lesson itself teaches."""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from app.services.vocabulary_content import letters, meanings_overlap

QUESTION_COUNT = 5
OPTION_COUNT = 4
ROOT_PLAN = ("meaning", "word", "fill_blank", "root_family", "meaning")
GROUP_PLAN = ("meaning", "word", "fill_blank", "meaning", "fill_blank")
CONTENT_TAGS = frozenset({"N", "PN", "ADJ", "V"})
GAP = "ـــ"


class VocabularyQuizError(ValueError):
    """The lesson cannot supply a complete quiz."""


@dataclass(frozen=True)
class Entry:
    word_id: int
    text: str
    gloss: str
    pos_tag: str | None
    root: str | None


@dataclass(frozen=True)
class VocabularyQuestion:
    type: str
    prompt: str
    options: tuple[str, ...]
    answer: str
    explanation: str
    word_id: int
    gloss: str
    example: dict[str, Any] | None = None
    hides_word: bool = False


def lesson_entries(content: dict[str, Any]) -> list[Entry]:
    return [
        Entry(w["word_id"], w["text_uthmani"], w["gloss"], w["pos_tag"], content.get("root"))
        for w in content["forms"]
    ]


def _distractors(
    target: Entry,
    groups: Iterable[Sequence[Entry]],
    rng: random.Random,
    allowed: Callable[[Entry], bool] = lambda entry: True,
) -> list[Entry]:
    """Pick three wrong options that could not also be right."""
    chosen: list[Entry] = []
    for group in groups:
        candidates = list(group)
        rng.shuffle(candidates)
        candidates.sort(key=lambda entry: entry.pos_tag != target.pos_tag)
        for entry in candidates:
            if len(chosen) == OPTION_COUNT - 1:
                return chosen
            if target.root is not None and entry.root == target.root:
                continue
            if any(
                letters(entry.text) == letters(other.text)
                or meanings_overlap(entry.gloss, other.gloss)
                for other in (target, *chosen)
            ):
                continue
            if allowed(entry):
                chosen.append(entry)
    if len(chosen) < OPTION_COUNT - 1:
        raise VocabularyQuizError("Not enough different words for the wrong options")
    return chosen


def _shuffled(answer: str, others: Iterable[str], rng: random.Random) -> tuple[str, ...]:
    options = [answer, *others]
    rng.shuffle(options)
    return tuple(options)


def _place(example: dict[str, Any]) -> str:
    return f"{example['surah_number']}:{example['ayah_number']}"


def _token(example: dict[str, Any]) -> str:
    return next(
        str(word["text_uthmani"])
        for word in example["words"]
        if word["word_id"] == example["word_id"]
    )


def _hides_answer(example: dict[str, Any]) -> bool:
    """Tell whether a gap leaves no other copy of the answer, even after و or ف."""
    answer = letters(_token(example))
    copies = {answer, f"و{answer}", f"ف{answer}"}
    return not any(
        letters(word["text_uthmani"]) in copies
        for word in example["words"]
        if word["word_id"] != example["word_id"]
    )


def _meaning(entry: Entry, example: dict[str, Any], wrong: list[Entry], rng: random.Random) -> VocabularyQuestion:
    return VocabularyQuestion(
        type="meaning",
        prompt="What does the highlighted word mean?",
        options=_shuffled(entry.gloss, (item.gloss for item in wrong), rng),
        answer=entry.gloss,
        explanation=f"{_token(example)} means “{entry.gloss}”, as in {_place(example)}.",
        word_id=example["word_id"],
        gloss=entry.gloss,
        example=example,
    )


def _fill(entry: Entry, example: dict[str, Any], wrong: list[Entry], rng: random.Random) -> VocabularyQuestion:
    answer = _token(example)
    return VocabularyQuestion(
        type="fill_blank",
        prompt=f"Which word completes the ayah? It means “{entry.gloss}”.",
        options=_shuffled(answer, (item.text for item in wrong), rng),
        answer=answer,
        explanation=f"{answer} completes {_place(example)}. It means “{entry.gloss}”.",
        word_id=example["word_id"],
        gloss=entry.gloss,
        example=example,
        hides_word=True,
    )


def _word(entry: Entry, wrong: list[Entry], rng: random.Random) -> VocabularyQuestion:
    return VocabularyQuestion(
        type="word",
        prompt=f"Which word means “{entry.gloss}”?",
        options=_shuffled(entry.text, (item.text for item in wrong), rng),
        answer=entry.text,
        explanation=f"{entry.text} means “{entry.gloss}”.",
        word_id=entry.word_id,
        gloss=entry.gloss,
    )


def _root_family(
    entry: Entry, root_letters: str, wrong: list[Entry], rng: random.Random
) -> VocabularyQuestion:
    return VocabularyQuestion(
        type="root_family",
        prompt=f"Which word comes from the root {root_letters}?",
        options=_shuffled(entry.text, (item.text for item in wrong), rng),
        answer=entry.text,
        explanation=f"{entry.text} (“{entry.gloss}”) comes from the root {root_letters}.",
        word_id=entry.word_id,
        gloss=entry.gloss,
    )


def build_quiz(
    content: dict[str, Any],
    earlier: Sequence[Entry],
    later: Sequence[Entry],
    rng: random.Random,
) -> list[VocabularyQuestion]:
    """Return five different questions, taking wrong options from nearby lessons.

    When a short lesson runs out of new questions, one from an earlier lesson is
    asked again as review.
    """
    entries = lesson_entries(content)
    examples = {word["word_id"]: word["examples"] for word in content["words"]}
    gaps = {key: [x for x in found if _hides_answer(x)] for key, found in examples.items()}
    own = entries if content["kind"] == "words" else []
    near = [*earlier, *later]
    groups = (own, near)

    asked: set[tuple[str, int]] = set()
    shown: Counter[int] = Counter()
    used_examples: set[int] = set()
    questions: list[VocabularyQuestion] = []

    def next_entry(kind: str, pool: Sequence[Entry]) -> Entry | None:
        free = [entry for entry in pool if (kind, entry.word_id) not in asked]
        return min(free, key=lambda e: shown[e.word_id], default=None)

    for kind in ROOT_PLAN if content["kind"] == "root" else GROUP_PLAN:
        ayat = gaps if kind == "fill_blank" else examples
        pool = entries[1:] + entries[:1] if kind == "root_family" else entries
        if kind == "fill_blank":
            pool = [e for e in entries if gaps[e.word_id]]
        entry = next_entry(kind, pool)
        example = None
        if entry is None and kind in ("meaning", "fill_blank"):
            entry = next(
                (e for e in pool if any(x["word_id"] not in used_examples for x in ayat[e.word_id])),
                None,
            )
        if entry is not None and kind in ("meaning", "fill_blank"):
            found = ayat[entry.word_id]
            example = next((x for x in found if x["word_id"] not in used_examples), found[0])
        if entry is None:
            review = [e for e in (*reversed(earlier), *later) if ("word", e.word_id) not in asked]
            if not review:
                raise VocabularyQuizError("The lesson has too few words for a quiz")
            entry, kind = review[0], "word"
        asked.add((kind, entry.word_id))
        shown[entry.word_id] += 1
        if kind == "root_family":
            wrong = _distractors(entry, groups, rng, lambda item: item.root is not None)
            questions.append(_root_family(entry, content["root_letters"], wrong, rng))
            continue
        wrong = _distractors(entry, groups, rng)
        if example is None:
            questions.append(_word(entry, wrong, rng))
            continue
        used_examples.add(example["word_id"])
        build = _fill if kind == "fill_blank" else _meaning
        questions.append(build(entry, example, wrong, rng))
    return questions


PLACEMENT_KINDS = ("meaning", "word", "fill_blank", "root_family")


def _placement_question(
    kind: str,
    content: dict[str, Any],
    near: Sequence[Entry],
    asked: set[tuple[str, int]],
    shown: set[int],
    rng: random.Random,
) -> VocabularyQuestion | None:
    """Ask one question of this kind about a word of the lesson, or None."""
    if kind == "root_family" and content["kind"] != "root":
        return None
    examples = {word["word_id"]: word["examples"] for word in content["words"]}
    entries = [e for e in lesson_entries(content) if (kind, e.word_id) not in asked]
    for entry in sorted(entries, key=lambda e: e.word_id in shown):
        example = None
        if kind in ("meaning", "fill_blank"):
            found = examples[entry.word_id]
            if kind == "fill_blank":
                found = [item for item in found if _hides_answer(item)]
            if not found:
                continue
            example = found[0]
        try:
            wrong = _distractors(
                entry,
                (near,),
                rng,
                lambda item: kind != "root_family" or item.root is not None,
            )
        except VocabularyQuizError:
            continue
        asked.add((kind, entry.word_id))
        shown.add(entry.word_id)
        if kind == "root_family":
            return _root_family(entry, content["root_letters"], wrong, rng)
        if example is None:
            return _word(entry, wrong, rng)
        return (_fill if kind == "fill_blank" else _meaning)(entry, example, wrong, rng)
    return None


def build_placement(
    bands: Sequence[tuple[Sequence[dict[str, Any]], int]], rng: random.Random
) -> list[VocabularyQuestion]:
    """Build the placement test: for each band of lessons, this many questions."""
    everything = [entry for lessons, _ in bands for item in lessons for entry in lesson_entries(item)]
    asked: set[tuple[str, int]] = set()
    shown: set[int] = set()
    questions: list[VocabularyQuestion] = []
    for lessons, wanted in bands:
        own = [entry for item in lessons for entry in lesson_entries(item)]
        near = own if len(own) > OPTION_COUNT * 3 else everything
        taken = 0
        for turn in range(wanted * len(PLACEMENT_KINDS)):
            if taken == wanted or not lessons:
                break
            content = lessons[turn % len(lessons)]
            for step in range(len(PLACEMENT_KINDS)):
                kind = PLACEMENT_KINDS[(taken + step) % len(PLACEMENT_KINDS)]
                question = _placement_question(kind, content, near, asked, shown, rng)
                if question is not None:
                    questions.append(question)
                    taken += 1
                    break
        if taken < wanted:
            raise VocabularyQuizError("There are too few lessons for a placement test")
    return questions
