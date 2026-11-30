from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "evaluate_srs.py"
SPEC = importlib.util.spec_from_file_location("evaluate_srs", SCRIPT_PATH)
assert SPEC and SPEC.loader
MOD = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MOD
SPEC.loader.exec_module(MOD)


def test_mature_card_filtering_and_target_math() -> None:
    rows = [
        {"rating": 3, "previous_interval_days": 21, "undone": 0},
        {"rating": 1, "previous_interval_days": 30, "undone": 0},
        {"rating": 4, "previous_interval_days": 10, "undone": 0},
        {"rating": 4, "previous_interval_days": 40, "undone": 1},
    ]
    report = MOD.compute_mature_retention(rows, min_days=2, target=0.80)
    assert report.total_reviews == 4
    assert report.mature_reviews == 2
    assert report.successful_mature_reviews == 1
    assert report.retention == 0.5
    assert report.meets_target is False
    assert report.sample_size_sufficient is True


def test_insufficient_sample_is_honest() -> None:
    rows = [{"rating": 4, "previous_interval_days": 25, "undone": 0}]
    report = MOD.compute_mature_retention(rows, min_days=30, target=0.80)
    assert report.mature_reviews == 1
    assert report.retention == 1.0
    assert report.sample_size_sufficient is False
    assert report.meets_target is None
