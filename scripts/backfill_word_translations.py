#!/usr/bin/env python3
"""Backfill words.translation_en / words.transliteration from EQTB (Quranic.csv)."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select, update  # noqa: E402

from app.core.logging import get_logger, setup_logging  # noqa: E402
from app.db.session import async_session_factory, engine  # noqa: E402
from app.models.quran import Surah, Verse, Word  # noqa: E402

sys.path.insert(0, str(ROOT_DIR / "scripts"))
from ingest_quran import parse_eqtb  # noqa: E402, N806

logger = get_logger("scripts.backfill_word_translations")


async def main_async(corpus_dir: Path, dry_run: bool) -> None:
    eqtb_path = next(
        (corpus_dir / name for name in ("Quranic.csv", "eqtb.csv", "Quranic.tsv") if (corpus_dir / name).exists()),
        None,
    )
    if eqtb_path is None:
        raise SystemExit(f"EQTB file not found in {corpus_dir}")
    eqtb_words, _ = parse_eqtb(eqtb_path)
    logger.info("Parsed %d EQTB words", len(eqtb_words))

    async with async_session_factory() as session:
        # One query for the verse map (was one query per surah lookup).
        verse_lookup: dict[tuple[int, int], int] = {
            (surah_number, ayah): vid
            for vid, surah_number, ayah in (
                await session.execute(
                    select(Verse.id, Surah.number, Verse.ayah_number).join(Surah, Surah.id == Verse.surah_id)
                )
            ).all()
        }
        # One query for the words that still have a missing field.
        needs_update: dict[tuple[int, int], int] = {
            (vid, pos): wid
            for wid, vid, pos in (
                await session.execute(
                    select(Word.id, Word.verse_id, Word.position).where(
                        (Word.translation_en.is_(None))
                        | (Word.transliteration.is_(None))
                        | (Word.text_imlaei.is_(None))
                    )
                )
            ).all()
        }

        params: list[dict[str, object]] = []
        for (s, a, w), info in eqtb_words.items():
            translation = info["translation_en"] if isinstance(info["translation_en"], str) else None
            translit = info["transliteration"] if isinstance(info["transliteration"], str) else None
            text_imlaei = info["text_imlaei"] if isinstance(info["text_imlaei"], str) else None
            if translation is None and translit is None and text_imlaei is None:
                continue
            vid = verse_lookup.get((s, a))
            if vid is None:
                continue
            wid = needs_update.get((vid, w))
            if wid is None:
                continue
            params.append(
                {"id": wid, "translation_en": translation, "transliteration": translit, "text_imlaei": text_imlaei}
            )

        updated = len(params)
        logger.info("%d words need translation/transliteration/imlaei values", updated)
        if not dry_run:
            # ORM bulk UPDATE by primary key: sent as executemany in chunks.
            for start in range(0, len(params), 2000):
                await session.execute(update(Word), params[start : start + 2000])
                logger.info("Updated %d / %d words", min(start + 2000, updated), updated)
        if dry_run:
            await session.rollback()
            logger.info("Dry run: %d words would be updated", updated)
        else:
            await session.commit()
            logger.info("Updated %d words", updated)
    await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus-dir", default=str(ROOT_DIR / "data" / "corpus"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    setup_logging(level="INFO")
    asyncio.run(main_async(Path(args.corpus_dir), args.dry_run))


if __name__ == "__main__":
    main()
