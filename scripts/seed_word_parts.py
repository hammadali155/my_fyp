#!/usr/bin/env python3
"""Store every word part and unwritten word of the treebank in ``word_parts``.

Reads data/corpus/Quranic.csv, and quran-morphology.txt when present to fill in
verb forms the treebank leaves out. Safe to rerun: the table is replaced.

Usage (from backend/): uv run python ../scripts/seed_word_parts.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.db.session import async_session_factory, engine, init_db  # noqa: E402
from app.services.word_parts_seed import (  # noqa: E402
    read_treebank,
    read_verb_forms,
    seed_word_parts,
)

TREEBANK = ROOT_DIR / "data" / "corpus" / "Quranic.csv"
CORRECTED = ROOT_DIR / "backend" / "data" / "corpus" / "quran-morphology.txt"


async def main() -> None:
    if not TREEBANK.exists():
        raise SystemExit(f"Treebank not found: {TREEBANK}")
    await init_db()
    async with async_session_factory() as db:
        parts = await seed_word_parts(db, read_treebank(TREEBANK), read_verb_forms(CORRECTED))
        await db.commit()
    await engine.dispose()
    print(f"word_parts={len(parts)}")


if __name__ == "__main__":
    asyncio.run(main())
