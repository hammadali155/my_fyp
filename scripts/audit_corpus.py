#!/usr/bin/env python3
"""Check the corpus files against each other and write the reports.

Read-only for the data: it writes three files under docs/evaluation/:
corpus-audit.md (what agrees and what does not), irab-review.md (a sheet for an
Arabic teacher) and irab-doubts.csv (every word part whose tags contradict).

Usage (from backend/): uv run python ../scripts/audit_corpus.py
"""

from __future__ import annotations

import asyncio
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from sqlalchemy import select  # noqa: E402

from app.db.session import async_session_factory, engine  # noqa: E402
from app.models.quran import Surah, Verse, Word  # noqa: E402
from app.services.irab import Sentence, Statement, is_shown, state  # noqa: E402
from app.services.word_parts import HIDDEN, Part, read_parts  # noqa: E402
from app.services.word_parts_seed import read_treebank, read_verb_forms  # noqa: E402

CORPUS = ROOT_DIR / "data" / "corpus"
CORRECTED = ROOT_DIR / "backend" / "data" / "corpus" / "quran-morphology.txt"
REPORTS = ROOT_DIR / "docs" / "evaluation"
SAMPLE_AYAT = [
    *((1, ayah) for ayah in range(1, 8)),
    *((112, ayah) for ayah in range(1, 5)),
    *((103, ayah) for ayah in range(1, 4)),
    (2, 2),
    (2, 3),
]
MOODS = {"IND": None, "SUBJ": "SUBJ", "JUS": "JUS"}
RULES_SHOWN = 80


def read_corrected_moods(path: Path) -> dict[tuple[int, int, int], str | None]:
    moods: dict[tuple[int, int, int], str | None] = {}
    if not path.exists():
        return moods
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = line.split("\t")
        if len(cells) == 4 and cells[2] == "V" and "IMPF" in cells[3]:
            found = re.search(r"MOOD:(\w+)", cells[3])
            surah, ayah, word, _ = (int(item) for item in cells[0].split(":"))
            if found:
                moods[(surah, ayah, word)] = MOODS.get(found.group(1))
    return moods


def place(part: Part) -> str:
    return f"{part.surah}:{part.ayah} word {part.position}"


async def load_texts() -> dict[tuple[int, int, int], str]:
    async with async_session_factory() as db:
        rows = await db.execute(
            select(Surah.number, Verse.ayah_number, Word.position, Word.text_uthmani)
            .join(Verse, Verse.id == Word.verse_id)
            .join(Surah, Surah.id == Verse.surah_id)
        )
        texts = {(surah, ayah, position): text for surah, ayah, position, text in rows.all()}
    await engine.dispose()
    return texts


def main() -> None:
    texts = asyncio.run(load_texts())
    rows = read_treebank(CORPUS / "Quranic.csv")
    forms = read_verb_forms(CORRECTED)
    plain = read_parts(rows, texts)
    parts = read_parts(rows, texts, forms)
    groups: dict[tuple[int, int], list[Part]] = defaultdict(list)
    for part in parts:
        groups[(part.surah, part.sentence)].append(part)
    sentences = {key: Sentence(items) for key, items in groups.items()}
    shown: list[tuple[Part, Statement]] = [
        (part, state(part, sentences[(part.surah, part.sentence)]))
        for part in parts
        if is_shown(part)
    ]

    moods = read_corrected_moods(CORRECTED)
    present = [p for p in parts if p.tense == "IMPF" and p.kind == "stem"]
    same_mood = sum(
        moods.get((p.surah, p.ayah, p.position), p.mood) == p.mood for p in present
    )
    filled = sum(a.form != b.form for a, b in zip(plain, parts, strict=True))
    doubts = [(part, said) for part, said in shown if said.doubt]
    reasons = Counter(
        re.sub(r"«[^»]*»", "«…»", re.sub(r"marks it \S+", "marks it with another case", said.doubt or ""))
        for _, said in doubts
    )
    roles_per_word = Counter(
        (p.surah, p.ayah, p.position)
        for p in parts
        if p.kind != HIDDEN and p.role not in (None, "NonRel")
    )
    REPORTS.mkdir(parents=True, exist_ok=True)
    write_audit(parts, texts, shown, doubts, reasons, present, same_mood, filled, roles_per_word)
    write_doubts(doubts, texts)
    write_review(shown, doubts, texts)
    print(f"parts={len(shown)} doubts={len(doubts)}")


def write_audit(
    parts: list[Part],
    texts: dict[tuple[int, int, int], str],
    shown: list[tuple[Part, Statement]],
    doubts: list[tuple[Part, Statement]],
    reasons: Counter[str],
    present: list[Part],
    same_mood: int,
    filled: int,
    roles_per_word: Counter[tuple[int, int, int]],
) -> None:
    hidden = [p for p in parts if p.kind == HIDDEN]
    share = 100 * len(doubts) / len(shown)
    lines = [
        "# Corpus audit",
        "",
        "Written by `scripts/audit_corpus.py`; do not edit by hand.",
        "",
        "This finds tags that contradict each other. A tag that is wrong but consistent is not",
        "found here, so this is not an accuracy figure.",
        "",
        f"- Words: {len(texts):,}. Every word is rebuilt exactly from its parts.",
        f"- Written parts: {len(parts) - len(hidden):,}. Unwritten words: {len(hidden):,}, "
        f"of which {sum(p.pos == 'PRON' for p in hidden):,} are hidden pronouns.",
        f"- Words with more than one grammatical role: {sum(v > 1 for v in roles_per_word.values()):,}.",
        f"- Present-tense verbs: {len(present):,}. Both morphology sources give the same mood "
        f"for {same_mood:,}.",
        f"- Verb forms filled in from the corrected copy: {filled}.",
        f"- Parts given an i'rab: {len(shown):,}. Marked \"needs checking\": {len(doubts):,} ({share:.1f}%).",
        "",
        "## Why parts are marked",
        "",
        *(f"- {count}: {reason}" for reason, count in reasons.most_common()),
        "",
        "The full list is in `irab-doubts.csv`.",
        "",
    ]
    (REPORTS / "corpus-audit.md").write_text("\n".join(lines), encoding="utf-8")


def write_doubts(
    doubts: list[tuple[Part, Statement]], texts: dict[tuple[int, int, int], str]
) -> None:
    with (REPORTS / "irab-doubts.csv").open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(
            ["surah", "ayah", "word", "word_text", "part", "shown_irab", "source_role",
             "source_case", "why", "teacher_correction"]
        )
        for part, said in doubts:
            word = texts[(part.surah, part.ayah, part.position)]
            writer.writerow(
                [part.surah, part.ayah, part.position, word, part.text, said.ar, part.role,
                 part.case, said.doubt, ""]
            )


def write_review(
    shown: list[tuple[Part, Statement]],
    doubts: list[tuple[Part, Statement]],
    texts: dict[tuple[int, int, int], str],
) -> None:
    examples: dict[str, tuple[Part, Statement]] = {}
    counts: Counter[str] = Counter()
    for part, said in shown:
        if said.doubt:
            continue
        rule = re.sub(r"«[^»]*»", "«…»", said.ar)
        counts[rule] += 1
        known = examples.get(rule)
        if known is None or known[0].surah < 78 <= part.surah:
            examples[rule] = (part, said)
    top = counts.most_common(RULES_SHOWN)
    covered = 100 * sum(count for _, count in top) / sum(counts.values())
    lines = [
        "# I'rab checking sheet for an Arabic teacher",
        "",
        "Written by `scripts/audit_corpus.py`. **No teacher has checked this yet.**",
        "",
        "The app builds each i'rab from the tags of the Extended Quranic Treebank by fixed rules.",
        "Please write ✓ or the correct wording after each line.",
        "",
        "## 1. The wording of the rules",
        "",
        f"There are {len(counts)} different wordings. These {len(top)} cover {covered:.0f}% of the Quran.",
        "",
    ]
    for number, (rule, count) in enumerate(top, start=1):
        part, _ = examples[rule]
        word = texts[(part.surah, part.ayah, part.position)]
        detail = f"the part «{part.text}» of " if part.text not in ("", word) else ""
        lines.append(f"{number}. {rule} — {count:,} times. Example: {detail}{word} ({place(part)}). Check: ____")
    lines += ["", "## 2. Complete ayat", ""]
    by_ayah: dict[tuple[int, int], list[tuple[Part, Statement]]] = defaultdict(list)
    for part, said in shown:
        by_ayah[(part.surah, part.ayah)].append((part, said))
    for key in SAMPLE_AYAT:
        lines += [f"### {key[0]}:{key[1]}", ""]
        for part, said in sorted(by_ayah[key], key=lambda item: (item[0].position, item[0].part)):
            if part.pos != "DET":
                lines.append(f"- {part.text}: {said.ar}. Check: ____")
        lines.append("")
    lines += [
        "## 3. Words where the source contradicts itself",
        "",
        f"{len(doubts)} parts are listed in `irab-doubts.csv`, with an empty last column for the",
        "correction. The app shows these with a \"needs checking\" note.",
        "",
    ]
    (REPORTS / "irab-review.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
