from __future__ import annotations

import csv
from pathlib import Path
from typing import cast

from sqlalchemy import Table, delete, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.quran import Surah, Verse, Word, WordPart
from app.services.word_parts import Part, read_parts

logger = get_logger("services.word_parts_seed")

BATCH = 2000


def read_treebank(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-16", newline="") as source:
        return list(csv.DictReader(source, delimiter="\t"))


def read_verb_forms(path: Path) -> dict[tuple[int, int, int], int]:
    """Read each verb's form from the corrected copy of the morphology file."""
    forms: dict[tuple[int, int, int], int] = {}
    if not path.exists():
        return forms
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = line.split("\t")
        if len(cells) < 4 or cells[2] != "V":
            continue
        surah, ayah, word, _ = (int(item) for item in cells[0].split(":"))
        form = next((item[3:] for item in cells[3].split("|") if item.startswith("VF:")), "")
        if form.isdigit():
            forms[(surah, ayah, word)] = int(form)
    return forms


async def seed_word_parts(
    db: AsyncSession,
    rows: list[dict[str, str]],
    forms: dict[tuple[int, int, int], int] | None = None,
) -> list[Part]:
    """Replace the stored word parts with the treebank's; the caller commits."""
    verses = {
        (surah, ayah): verse_id
        for verse_id, surah, ayah in (
            await db.execute(
                select(Verse.id, Surah.number, Verse.ayah_number).join(
                    Surah, Surah.id == Verse.surah_id
                )
            )
        ).all()
    }
    places = {verse_id: place for place, verse_id in verses.items()}
    texts = {
        (*places[verse_id], position): text
        for verse_id, position, text in (
            await db.execute(select(Word.verse_id, Word.position, Word.text_uthmani))
        ).all()
    }
    known = [
        row for row in rows if (int(row["chapter_id"]), int(row["verse_id"])) in verses
    ]
    parts = read_parts(known, texts, forms)
    values = []
    for part in parts:
        value = dict(vars(part))
        surah, ayah = value.pop("surah"), value.pop("ayah")
        values.append(
            {"verse_id": verses[(surah, ayah)], "surah_number": surah, "ayah_number": ayah, **value}
        )
    table = cast(Table, WordPart.__table__)
    await db.execute(delete(table))
    for start in range(0, len(values), BATCH):
        await db.execute(insert(table), values[start : start + BATCH])
    await db.flush()
    logger.info("Stored %d word parts", len(values))
    return parts
