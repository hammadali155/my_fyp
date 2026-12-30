#!/usr/bin/env python3
"""Make every ``words.text_uthmani`` equal its spelling in the verse text.

This restores the vowel marks the treebank file lacks for surahs 9-58.

Reports by default and writes only with ``--apply``. Flashcards whose front is
an exact copy of a repaired word are updated too. Rerun ``seed_lessons.py`` and
``seed_curriculum.py`` afterwards. Run from ``backend/``::

    uv run python ../scripts/repair_word_texts.py
    uv run python ../scripts/repair_word_texts.py --apply
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select, update  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from app.core.logging import setup_logging  # noqa: E402
from app.db.session import async_session_factory, engine  # noqa: E402
from app.models.quran import Surah, Verse, Word  # noqa: E402
from app.models.srs import SRSCard  # noqa: E402
from app.services.word_texts import verified_texts  # noqa: E402

BATCH = 5000


@dataclass
class Report:
    words: int = 0
    changed: int = 0
    unconfirmed: int = 0
    cards: int = 0
    surahs: set[int] = field(default_factory=set)
    examples: list[str] = field(default_factory=list)
    unconfirmed_places: list[str] = field(default_factory=list)


async def repair(db: AsyncSession, *, apply: bool) -> Report:
    """Compare every word with its verse; the caller commits."""
    report = Report()
    words: dict[int, list[tuple[int, str, list[str]]]] = defaultdict(list)
    for word_id, verse_id, text, features in (
        await db.execute(
            select(Word.id, Word.verse_id, Word.text_uthmani, Word.features_json).order_by(
                Word.verse_id, Word.position
            )
        )
    ).all():
        forms = [str(item.get("form", "")) for item in (features or {}).get("segments", [])]
        words[verse_id].append((word_id, text, forms))

    changes: dict[int, tuple[str, str]] = {}
    for verse_id, surah, ayah, verse_text in (
        await db.execute(
            select(Verse.id, Surah.number, Verse.ayah_number, Verse.text_uthmani)
            .join(Surah, Surah.id == Verse.surah_id)
            .order_by(Surah.number, Verse.ayah_number)
        )
    ).all():
        rows = words.get(verse_id, [])
        report.words += len(rows)
        verified = verified_texts(verse_text, [(text, forms) for _, text, forms in rows], ayah == 1)
        for (word_id, text, _), new in zip(rows, verified, strict=True):
            if new is None:
                report.unconfirmed += 1
                report.unconfirmed_places.append(f"{surah}:{ayah} {text}")
            elif text != new:
                changes[word_id] = (text, new)
                report.surahs.add(surah)
                if len(changes) % 6000 == 1:
                    report.examples.append(f"{surah}:{ayah}  {text}  ->  {new}")
    report.changed = len(changes)

    cards = [
        {"id": card_id, "front": changes[word_id][1]}
        for card_id, word_id, front in (
            await db.execute(
                select(SRSCard.id, SRSCard.word_id, SRSCard.front).where(
                    SRSCard.word_id.is_not(None)
                )
            )
        ).all()
        if word_id in changes and front == changes[word_id][0]
    ]
    report.cards = len(cards)

    if apply:
        rows_to_write = [
            {"id": word_id, "text_uthmani": new} for word_id, (_, new) in changes.items()
        ]
        for start in range(0, len(rows_to_write), BATCH):
            await db.execute(update(Word), rows_to_write[start : start + BATCH])
        if cards:
            await db.execute(update(SRSCard), cards)
    return report


async def run(apply: bool) -> None:
    async with async_session_factory() as session:
        report = await repair(session, apply=apply)
        if apply:
            await session.commit()
    await engine.dispose()
    print(f"words checked:            {report.words}")
    print(f"words {'repaired' if apply else 'to repair'}:          {report.changed}")
    if report.surahs:
        print(f"surahs affected:          {len(report.surahs)} ({min(report.surahs)}-{max(report.surahs)})")
    print(f"flashcard fronts updated: {report.cards}")
    print(f"left alone, unconfirmed:  {report.unconfirmed}")
    for line in report.unconfirmed_places[:40]:
        print(f"  {line}")
    print("examples:")
    for line in report.examples:
        print(f"  {line}")
    if not apply:
        print("Nothing was written. Add --apply to write.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Write the changes")
    args = parser.parse_args()
    setup_logging(level="WARNING")
    asyncio.run(run(args.apply))


if __name__ == "__main__":
    main()
