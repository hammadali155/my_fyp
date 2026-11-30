#!/usr/bin/env python3
"""Evaluate Nahw role and head accuracy against the EQTB gold corpus.

Gold rows come from read-only sqlite; parser output comes directly from a
sidecar /parse endpoint, never from /api/v1/nahw/parse (which returns the
corpus gold for Quranic text). Reporting separates canonical role_key
agreement from raw dep_label agreement, and treats dependency heads as
(surah, ayah, index) references so the EQTB -1/0 sentinels are not compared
as ordinary positions.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.nahw_mapping import dep_label_to_role, normalize_dep_label  # noqa: E402
from app.services.nahw_service import role_info  # noqa: E402


@dataclass(frozen=True)
class TokenRecord:
    position: int
    surah_number: int | None = None
    ayah_number: int | None = None
    text: str | None = None
    role: str | None = None
    dep_label: str | None = None
    head_index: int | None = None
    head_surah_number: int | None = None
    head_ayah_number: int | None = None
    irab: str | None = None


@dataclass(frozen=True)
class AlignedPair:
    gold: TokenRecord
    predicted: TokenRecord


@dataclass(frozen=True)
class SkippedToken:
    position: int
    reason: str
    side: Literal["gold", "predicted"] = "gold"


@dataclass(frozen=True)
class Alignment:
    pairs: tuple[AlignedPair, ...]
    skipped: tuple[SkippedToken, ...]


@dataclass(frozen=True)
class RoleScore:
    gold_key: str
    predicted_key: str
    role_agreement: bool
    raw_agreement: bool


def align_tokens(gold: list[TokenRecord], predicted: list[TokenRecord]) -> Alignment:
    by_position: dict[int, TokenRecord] = {}
    extra: list[SkippedToken] = []
    for token in predicted:
        if token.position in by_position:
            extra.append(SkippedToken(token.position, "duplicate predicted token", "predicted"))
            continue
        by_position[token.position] = token

    pairs: list[AlignedPair] = []
    seen: set[int] = set()
    for token in gold:
        if token.position in seen:
            extra.append(SkippedToken(token.position, "duplicate gold token"))
            continue
        seen.add(token.position)
        match = by_position.get(token.position)
        if match is None:
            extra.append(SkippedToken(token.position, "predicted token missing"))
            continue
        pairs.append(AlignedPair(token, match))
    for position in by_position:
        if position not in seen:
            extra.append(SkippedToken(position, "no gold token at position", "predicted"))
    return Alignment(tuple(pairs), tuple(extra))


def score_role(gold: TokenRecord, predicted: TokenRecord) -> RoleScore:
    gold_key, _ = role_info(gold.role)
    predicted_role = dep_label_to_role(predicted.dep_label)
    gold_raw = normalize_dep_label(gold.dep_label or "")
    predicted_raw = normalize_dep_label(predicted.dep_label or "")
    return RoleScore(
        gold_key=gold_key,
        predicted_key=predicted_role.role_key,
        role_agreement=gold_key == predicted_role.role_key,
        raw_agreement=bool(gold_raw) and bool(predicted_raw) and gold_raw == predicted_raw,
    )


def _head_reference(token: TokenRecord) -> tuple[int | None, int | None, int | None]:
    if token.head_index is None or token.head_index <= 0:
        return (None, None, token.head_index)
    surah = token.head_surah_number if token.head_surah_number is not None else token.surah_number
    ayah = token.head_ayah_number if token.head_ayah_number is not None else token.ayah_number
    return (surah, ayah, token.head_index)


def score_head(gold: TokenRecord, predicted: TokenRecord) -> bool:
    gold_ref = _head_reference(gold)
    predicted_ref = _head_reference(predicted)
    if gold_ref[2] != predicted_ref[2]:
        return False
    if None in (gold_ref[0], gold_ref[1], predicted_ref[0], predicted_ref[1]):
        return True
    return gold_ref[:2] == predicted_ref[:2]


@dataclass(frozen=True)
class Summary:
    aligned_pairs: int
    skipped_gold_tokens: int
    extra_predicted_tokens: int
    skipped_tokens: int
    role_correct: int
    role_total: int
    role_accuracy: float | None
    raw_correct: int
    raw_total: int
    raw_accuracy: float | None
    head_correct: int
    head_total: int
    head_accuracy: float | None
    irab_correct: int
    irab_total: int
    irab_accuracy: float | None
    surface_mismatches: int


def _accuracy(correct: int, total: int) -> float | None:
    return correct / total if total else None


def summarize(alignment: Alignment) -> Summary:
    roles = [score_role(pair.gold, pair.predicted) for pair in alignment.pairs]
    raw_correct = sum(score.raw_agreement for score in roles)
    role_correct = sum(score.role_agreement for score in roles)
    head_correct = sum(score_head(pair.gold, pair.predicted) for pair in alignment.pairs)
    irab_pairs = [pair for pair in alignment.pairs if pair.predicted.irab is not None]
    irab_correct = sum(pair.gold.irab == pair.predicted.irab for pair in irab_pairs)
    surface_mismatches = sum(
        (pair.gold.text or "").strip() != (pair.predicted.text or "").strip()
        for pair in alignment.pairs
    )
    skipped_gold = sum(skipped.side == "gold" for skipped in alignment.skipped)
    extra_predicted = sum(skipped.side == "predicted" for skipped in alignment.skipped)
    total = len(alignment.pairs)
    return Summary(
        aligned_pairs=total,
        skipped_gold_tokens=skipped_gold,
        extra_predicted_tokens=extra_predicted,
        skipped_tokens=len(alignment.skipped),
        role_correct=role_correct,
        role_total=total,
        role_accuracy=_accuracy(role_correct, total),
        raw_correct=raw_correct,
        raw_total=total,
        raw_accuracy=_accuracy(raw_correct, total),
        head_correct=head_correct,
        head_total=total,
        head_accuracy=_accuracy(head_correct, total),
        irab_correct=irab_correct,
        irab_total=len(irab_pairs),
        irab_accuracy=_accuracy(irab_correct, len(irab_pairs)),
        surface_mismatches=surface_mismatches,
    )
