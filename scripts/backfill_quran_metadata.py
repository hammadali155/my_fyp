#!/usr/bin/env python3
"""Backfill verses.juz_number, verses.hizb_number and verses.page_number.

Boundaries come from the embedded Tanzil metadata in
``app/db/quran_metadata.py``. The script is idempotent: it recomputes every
verse and only writes rows whose stored values differ, so a rerun is a no-op.

Usage (from ``backend/``)::

    uv run python ../scripts/backfill_quran_metadata.py --dry-run
    uv run python ../scripts/backfill_quran_metadata.py
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402

from app.core.logging import get_logger, setup_logging  # noqa: E402
from app.db.session import async_session_factory  # noqa: E402
from app.models.quran import Surah, Verse  # noqa: E402
from app.services.quran_metadata import assignment_for, validate_metadata  # noqa: E402

logger = get_logger("scripts.backfill_quran_metadata")

BATCH_SIZE = 1000


async def backfill(dry_run: bool = False) -> dict[str, int]:
    problems = validate_metadata()
    if problems:
        raise SystemExit("Quran metadata is invalid:\n" + "\n".join(problems))

    stats = {"checked": 0, "updated": 0, "unchanged": 0, "skipped": 0}
    async with async_session_factory() as session:
        rows = (
            await session.execute(
                select(
                    Verse.id,
                    Verse.ayah_number,
                    Verse.juz_number,
                    Verse.hizb_number,
                    Verse.page_number,
                    Surah.number,
                ).join(Surah, Verse.surah_id == Surah.id)
            )
        ).all()

        for verse_id, ayah_number, juz, hizb, page, surah_number in rows:
            stats["checked"] += 1
            try:
                expected = assignment_for(surah_number, ayah_number)
            except ValueError as exc:
                logger.warning("Skipping verse %d: %s", verse_id, exc)
                stats["skipped"] += 1
                continue
            if (juz, hizb, page) == expected:
                stats["unchanged"] += 1
                continue
            stats["updated"] += 1
            if not dry_run:
                verse = await session.get(Verse, verse_id)
                if verse is not None:
                    verse.juz_number, verse.hizb_number, verse.page_number = expected
            if stats["updated"] % BATCH_SIZE == 0:
                logger.info("Processed %d verses", stats["checked"])
                if not dry_run:
                    await session.commit()

        if not dry_run:
            await session.commit()

    logger.info(
        "Checked %d verses: %d updated, %d unchanged, %d skipped%s",
        stats["checked"],
        stats["updated"],
        stats["unchanged"],
        stats["skipped"],
        " (dry run)" if dry_run else "",
    )
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Report without writing")
    args = parser.parse_args()
    setup_logging()
    asyncio.run(backfill(dry_run=args.dry_run))


if __name__ == "__main__":
    main()
