#!/usr/bin/env python3
"""Regenerate the boundary tables in ``app/db/quran_metadata.py``.

Reads a local Tanzil ``quran-data.xml`` and rewrites only the three tuple
blocks, leaving the rest of the module untouched. Download the metadata once
from https://tanzil.net/res/text/metadata/quran-data.xml (CC BY 3.0).

Usage (from ``backend/``)::

    uv run python ../scripts/generate_quran_metadata.py ../data/corpus/quran-data.xml
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.quran_metadata import parse_tanzil_metadata  # noqa: E402

MODULE_PATH = BACKEND_DIR / "app" / "db" / "quran_metadata.py"
BLOCKS = (("JUZ_STARTS", "juz", 6), ("HIZB_QUARTER_STARTS", "hizb_quarters", 4), ("PAGE_STARTS", "pages", 6))


def render_block(name: str, pairs: list[tuple[int, int]], per_line: int) -> str:
    lines = [
        "    " + ", ".join(f"({surah}, {ayah})" for surah, ayah in pairs[i : i + per_line]) + ","
        for i in range(0, len(pairs), per_line)
    ]
    return f"{name}: tuple[tuple[int, int], ...] = (\n" + "\n".join(lines) + "\n)"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xml", type=Path, help="Path to quran-data.xml")
    args = parser.parse_args()

    tables = parse_tanzil_metadata(args.xml)
    source = MODULE_PATH.read_text(encoding="utf-8")
    for name, key, per_line in BLOCKS:
        replacement = render_block(name, tables[key], per_line)
        pattern = re.compile(
            rf"{name}: tuple\[tuple\[int, int\], \.\.\.\] = \(\n.*?\n\)", re.S
        )
        source, count = pattern.subn(replacement, source, count=1)
        if count != 1:
            raise SystemExit(f"could not find the {name} block in {MODULE_PATH}")
    MODULE_PATH.write_text(source, encoding="utf-8")
    print(f"Updated {MODULE_PATH}")


if __name__ == "__main__":
    main()
