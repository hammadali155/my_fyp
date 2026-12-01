from __future__ import annotations

import pytest

from app.services.quran_metadata import (
    assignment_for,
    hizb_for,
    juz_for,
    page_for,
    validate_metadata,
)


def test_juz_boundaries_follow_the_mushaf() -> None:
    assert juz_for(1, 1) == 1
    assert juz_for(2, 141) == 1
    assert juz_for(2, 142) == 2
    assert juz_for(2, 253) == 3
    assert juz_for(78, 1) == 30


def test_page_boundaries_follow_the_mushaf() -> None:
    assert page_for(1, 1) == 1
    assert page_for(2, 1) == 2
    assert page_for(2, 6) == 3
    assert page_for(112, 1) == 604


def test_hizb_is_derived_from_quarters() -> None:
    assert hizb_for(1, 1) == 1
    assert hizb_for(2, 26) == 1
    assert hizb_for(2, 75) == 2


def test_assignment_combines_all_three_fields() -> None:
    assert assignment_for(1, 1) == (1, 1, 1)
    assert assignment_for(2, 142) == (2, 3, 22)


def test_unknown_positions_are_rejected() -> None:
    with pytest.raises(ValueError):
        juz_for(115, 1)
    with pytest.raises(ValueError):
        juz_for(1, 8)


def test_metadata_covers_the_whole_corpus() -> None:
    assert validate_metadata() == []
