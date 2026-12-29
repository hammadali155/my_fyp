#!/usr/bin/env python3
"""Regenerate ``app/db/form_i_vowels.py`` from the ingested corpus.

The middle vowels of a Form I verb are lexical, so they are read from the
vocalised stems in ``words.features_json`` (Quranic Arabic Corpus morphology)
and never guessed. When the corpus shows only the past or only the present, the
CAMeL Tools lexicon supplies the other half, but only for the same verb and only
when it has a single answer. Opens the database read-only.

Usage (from ``backend/``)::

    uv sync --extra nlp
    uv run python ../scripts/generate_form_i_vowels.py
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
MODULE_PATH = BACKEND_DIR / "app" / "db" / "form_i_vowels.py"

MARKS = "auio~"
HAMZAS = "'><&}|#"
IGNORED = "_@^,.-+%]["
ARABIC = dict(
    zip(
        "'bptvjHxd*rzs$SDTZEgfqklmnhwyA",
        "أبةتثجحخدذرزسشصضطظعغفقكلمنهويا",
        strict=True,
    )
)
DERIVED_FORM = re.compile(r"\([IVX]+\)")

CLASSICAL_PATTERNS = {("a", "a"), ("a", "i"), ("a", "u"), ("i", "a"), ("i", "i"), ("u", "u")}

Token = tuple[str, str]


def tokenize(stem: str) -> list[Token]:
    """Split a Buckwalter stem into (consonant, marks) pairs."""
    tokens: list[Token] = []
    for char in stem:
        if char in IGNORED:
            continue
        if char in MARKS:
            if tokens:
                tokens[-1] = (tokens[-1][0], tokens[-1][1] + char)
            continue
        letter = "'" if char in HAMZAS else "A" if char == "`" else char
        tokens.append((letter, ""))
    return tokens


def _short_vowel(marks: str) -> str | None:
    return next((mark for mark in marks if mark in "aui"), None)


def middle_vowel(stem: str, root: str, aspect: str) -> str | None:
    """Return the vowel that identifies the verb pattern, or None if hidden."""
    tokens = tokenize(stem)
    if aspect == "IMPF":
        if not tokens or _short_vowel(tokens[0][1]) != "a":
            return None
        tokens = tokens[1:]
    elif aspect == "IMPV" and tokens and tokens[0][0] in "{A":
        tokens = tokens[1:]
    if not tokens:
        return None
    first, second, third = root
    letters = [letter for letter, _ in tokens]

    if second == third and letters[:2] == [first, second] and "~" in tokens[1][1]:
        return None if aspect == "PERF" else _short_vowel(tokens[0][1])
    if third in "wy" and aspect == "PERF" and len(tokens) < 3:
        return None
    if second in "wy":
        if aspect == "PERF" or letters[0] != first:
            return None
        vowel = _short_vowel(tokens[0][1])
        return None if vowel == "a" and letters[1:2] in (["w"], ["y"]) else vowel
    if aspect == "PERF" and _short_vowel(tokens[0][1]) != "a":
        return None
    if first == "w" and aspect != "PERF" and letters[0] == "w":
        return None
    if letters[:2] == [first, second]:
        return _short_vowel(tokens[1][1])
    if first == "w" and aspect != "PERF" and letters[0] == second:
        return _short_vowel(tokens[0][1])
    if first == "'" and aspect == "IMPV" and letters[0] == second:
        return _short_vowel(tokens[0][1])
    return None


def collect(db_path: Path) -> dict[str, dict[str, dict[str, Counter[str]]]]:
    evidence: dict[str, dict[str, dict[str, Counter[str]]]] = defaultdict(
        lambda: defaultdict(lambda: {"past": Counter(), "present": Counter(), "all": Counter()})
    )
    connection = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        rows = connection.execute("SELECT features_json FROM words WHERE pos_tag = 'V'")
        for (raw,) in rows:
            for segment in json.loads(raw)["segments"]:
                features = segment["features"].split("|")
                root = (segment.get("root") or "").replace("A", "'")
                if "STEM" not in features or "POS:V" not in features or len(root) != 3:
                    continue
                if "PASS" in features or any(DERIVED_FORM.fullmatch(f) for f in features):
                    continue
                aspect = next((a for a in ("PERF", "IMPF", "IMPV") if a in features), None)
                if aspect is None:
                    continue
                lemma = evidence[root][segment["lemma"]]
                lemma["all"]["n"] += 1
                vowel = middle_vowel(segment["form"], root, aspect)
                if root[2] in "wy" and aspect != "PERF":
                    vowel = defective_vowel(segment["form"], root, vowel)
                if vowel:
                    lemma["past" if aspect == "PERF" else "present"][vowel] += 1
    finally:
        connection.close()
    return evidence


def defective_vowel(stem: str, root: str, vowel: str | None) -> str | None:
    """Trust a defective present only when the weak ending itself is written."""
    tokens = tokenize(stem)
    if len(tokens) < 2 or tokens[-2][0] != root[1]:
        return None
    ending = tokens[-1][0]
    return vowel if ending in {"w", "y", "Y", "A"} else None


def resolve(lemma: dict[str, Counter[str]]) -> tuple[str | None, str | None]:
    past = lemma["past"].most_common(1)[0][0] if lemma["past"] else None
    present = lemma["present"].most_common(1)[0][0] if lemma["present"] else None
    if past == "u":
        present = "u"
    if (past, present) == ("i", "u"):
        return None, None
    return past, present


def lexicon_patterns(analyzer: Any, root: str) -> set[tuple[str, str]]:
    """Return every (past, present) pair CAMeL lists for a Form I verb."""
    first, second, third = root
    past_words, present_words = [root], ["ي" + root]
    if third in "وي":
        past_words = [first + second + end for end in "اىي"]
        present_words = ["ي" + first + second + end for end in "ويى"]
    elif second in "وي":
        past_words = [first + "ا" + third]
        present_words = ["ي" + first + middle + third for middle in "ويا"]
    elif first == "و":
        present_words = ["ي" + second + third]

    vowels: dict[str, dict[str, set[str]]] = defaultdict(lambda: {"p": set(), "i": set()})
    marker = first if second in "وي" else second
    expected = ".".join("#" if letter in "ويأ" else letter for letter in root)
    for aspect, words in (("p", past_words), ("i", present_words)):
        for word in words:
            for item in analyzer.analyze(word):
                diac = item.get("diac", "")
                if (
                    item.get("pos") != "verb"
                    or item.get("asp") != aspect
                    or item.get("vox") != "a"
                    or item.get("root") != expected
                    or item.get("per") != "3"
                    or item.get("num") != "s"
                    or item.get("gen") != "m"
                    or "\u0651" in diac
                    or (aspect == "i" and not diac.startswith("يَ"))
                ):
                    continue
                match = re.search(marker + "([\u064e\u064f\u0650]|(?=[اى]))", diac)
                if match:
                    vowel = {"\u064f": "u", "\u0650": "i"}.get(match[1], "a")
                    vowels[item["lex"]][aspect].add(vowel)
    return {
        (past, present)
        for found in vowels.values()
        for past in found["p"]
        for present in found["i"]
    }


def complete(
    known: tuple[str | None, str | None], candidates: set[tuple[str, str]]
) -> tuple[str, str] | None:
    """Fill the missing half only if exactly one classical pattern fits."""
    fitting = {
        pair
        for pair in candidates & CLASSICAL_PATTERNS
        if all(want is None or want == got for want, got in zip(known, pair, strict=True))
    }
    return fitting.pop() if len(fitting) == 1 else None


def build_table(db_path: Path, analyzer: Any) -> tuple[dict[str, tuple[str, str]], set[str]]:
    table: dict[str, tuple[str, str]] = {}
    completed: set[str] = set()
    for buckwalter, lemmas in collect(db_path).items():
        main = max(lemmas.values(), key=lambda lemma: (lemma["all"]["n"], len(lemma["present"])))
        past, present = resolve(main)
        root = "".join(ARABIC[letter] for letter in buckwalter)
        if present and (root[1] == root[2] or root[1] in "وي"):
            past = "i" if present == "a" else "a"
        if past and present:
            if (past, present) in CLASSICAL_PATTERNS:
                table[root] = (past, present)
        elif past or present:
            pattern = complete((past, present), lexicon_patterns(analyzer, root))
            if pattern:
                table[root] = pattern
                completed.add(root)
    return dict(sorted(table.items())), completed


def render(table: dict[str, tuple[str, str]], completed: set[str]) -> str:
    lines = [
        '"""Form I (past, present) middle vowels attested in the corpus.',
        "",
        "Generated by ``scripts/generate_form_i_vowels.py`` from the Quranic Arabic",
        "Corpus morphology stored in ``words.features_json``. Do not edit by hand.",
        "Vowels are ``a``/``i``/``u``. For roots in ``LEXICON_COMPLETED`` the corpus shows",
        "one of the two vowels and the CAMeL Tools lexicon supplies the other.",
        '"""',
        "",
        "from __future__ import annotations",
        "",
        "FORM_I_VOWELS: dict[str, tuple[str, str]] = {",
    ]
    for root, (past, present) in table.items():
        lines.append(f'    "{root}": ("{past}", "{present}"),')
    lines += ["}", "", "LEXICON_COMPLETED: frozenset[str] = frozenset(", "    {"]
    lines += [f'        "{root}",' for root in sorted(completed)]
    return "\n".join([*lines, "    }", ")", ""])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=BACKEND_DIR / "jawhar.db")
    args = parser.parse_args()
    from camel_tools.morphology.analyzer import Analyzer
    from camel_tools.morphology.database import MorphologyDB

    table, completed = build_table(args.db, Analyzer(MorphologyDB.builtin_db()))
    MODULE_PATH.write_text(render(table, completed), encoding="utf-8")
    print(f"Wrote {len(table)} roots ({len(completed)} completed) to {MODULE_PATH}")


if __name__ == "__main__":
    main()
