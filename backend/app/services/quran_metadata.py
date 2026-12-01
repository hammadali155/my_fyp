"""Resolve a verse to its juz, hizb and mushaf page.

The boundary tables live in :mod:`app.db.quran_metadata` and come from Tanzil
``quran-data.xml``. A verse belongs to the marker with the greatest position at
or before it; this is the same rule the mushaf uses for the basmala of the
first page of a surah.
"""

from __future__ import annotations

from bisect import bisect_right
from typing import cast

from app.db.quran_metadata import HIZB_QUARTER_STARTS, JUZ_STARTS, PAGE_STARTS
from app.db.seed_data import SURAHS_DATA

_VERSE_COUNTS = {
    cast(int, surah["number"]): cast(int, surah["verse_count"])
    for surah in SURAHS_DATA
}
_MAX_SURAH = max(_VERSE_COUNTS)
_MAX_AYAH = _VERSE_COUNTS[_MAX_SURAH]


def _check_position(surah_number: int, ayah_number: int) -> None:
    limit = _VERSE_COUNTS.get(surah_number)
    if limit is None:
        raise ValueError(f"unknown surah {surah_number}")
    if not 1 <= ayah_number <= limit:
        raise ValueError(f"unknown ayah {surah_number}:{ayah_number}")


def _index_for(starts: tuple[tuple[int, int], ...], surah_number: int, ayah_number: int) -> int:
    _check_position(surah_number, ayah_number)
    return bisect_right(starts, (surah_number, ayah_number))


def juz_for(surah_number: int, ayah_number: int) -> int:
    return _index_for(JUZ_STARTS, surah_number, ayah_number)


def page_for(surah_number: int, ayah_number: int) -> int:
    return _index_for(PAGE_STARTS, surah_number, ayah_number)


def hizb_for(surah_number: int, ayah_number: int) -> int:
    quarter = _index_for(HIZB_QUARTER_STARTS, surah_number, ayah_number)
    return (quarter - 1) // 4 + 1


def assignment_for(surah_number: int, ayah_number: int) -> tuple[int, int, int]:
    return (
        juz_for(surah_number, ayah_number),
        hizb_for(surah_number, ayah_number),
        page_for(surah_number, ayah_number),
    )


def validate_metadata() -> list[str]:
    problems: list[str] = []
    for name, starts, expected in (
        ("juz", JUZ_STARTS, 30),
        ("quarter", HIZB_QUARTER_STARTS, 240),
        ("page", PAGE_STARTS, 604),
    ):
        if len(starts) != expected:
            problems.append(f"{name}: expected {expected} starts, found {len(starts)}")
        if starts[0] != (1, 1):
            problems.append(f"{name}: first start is {starts[0]}, expected (1, 1)")
        if list(starts) != sorted(starts) or len(set(starts)) != len(starts):
            problems.append(f"{name}: starts are not strictly increasing")
        for surah_number, ayah_number in starts:
            try:
                _check_position(surah_number, ayah_number)
            except ValueError as exc:
                problems.append(f"{name}: {exc}")

    previous = (0, 0, 0)
    for surah_number in range(1, _MAX_SURAH + 1):
        for ayah_number in range(1, _VERSE_COUNTS[surah_number] + 1):
            juz, hizb, page = assignment_for(surah_number, ayah_number)
            if not (1 <= juz <= 30 and 1 <= hizb <= 60 and 1 <= page <= 604):
                problems.append(f"out of range at {surah_number}:{ayah_number}: {(juz, hizb, page)}")
            if juz < previous[0] or hizb < previous[1] or page < previous[2]:
                problems.append(f"non-monotonic at {surah_number}:{ayah_number}")
                return problems
            previous = (juz, hizb, page)

    if previous != (30, 60, 604):
        problems.append(f"last verse resolves to {previous}, expected (30, 60, 604)")
    return problems
