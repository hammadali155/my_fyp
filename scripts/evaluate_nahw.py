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

import argparse
import csv
import json
import random
import sqlite3
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.services.nahw_mapping import dep_label_to_role, normalize_dep_label  # noqa: E402
from app.services.nahw_service import role_info  # noqa: E402

DEFAULT_DB = Path("/home/madi/my_fyp/backend/jawhar.db")
DEFAULT_OUT = ROOT_DIR / "docs/evaluation/nahw-token-errors.csv"
DEFAULT_OUT_DIR = ROOT_DIR / "docs/evaluation/nahw-runs"
MAX_SIDECAR_TEXT_CHARS = 500
SIDECAR_TIMEOUT_SECONDS = 300.0
ERROR_FIELDS = [
    "surah_number",
    "ayah_number",
    "position",
    "side",
    "reason",
    "gold_text",
    "predicted_text",
    "gold_role_key",
    "predicted_role_key",
    "gold_dep_label",
    "predicted_dep_label",
    "gold_head",
    "predicted_head",
    "gold_irab",
    "predicted_irab",
]


class EvaluationError(RuntimeError):
    pass


@dataclass(frozen=True)
class GoldVerse:
    surah_number: int
    ayah_number: int
    text: str
    tokens: tuple[TokenRecord, ...]

    @property
    def reference(self) -> str:
        return f"{self.surah_number}:{self.ayah_number}"

    @property
    def token_indexes(self) -> tuple[int, ...]:
        return tuple(token.position for token in self.tokens)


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
    token_index: int | None = None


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


@dataclass(frozen=True)
class DryRunReport:
    verses: tuple[GoldVerse, ...]
    errors: tuple[str, ...]

    @property
    def valid(self) -> bool:
        return not self.errors


@dataclass(frozen=True)
class EvaluationResult:
    summary: Summary
    error_rows: tuple[dict[str, Any], ...]
    verses_evaluated: int
    parser_name: str


def _connect_readonly(db_path: Path) -> sqlite3.Connection:
    if not db_path.is_file():
        raise EvaluationError(f"corpus database not found: {db_path}")
    return sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)


def _heldout_clause(heldout: tuple[int, int] | None, split: str) -> tuple[str, tuple[int, ...]]:
    if heldout is not None:
        return " AND s.number BETWEEN ? AND ?", heldout
    if split == "test":
        return " AND s.number % 2 = 0", ()
    return "", ()


def _length_clause(max_chars: int) -> str:
    if max_chars >= MAX_SIDECAR_TEXT_CHARS:
        return ""
    return f" AND LENGTH(v.text_imlaei) <= {max_chars}"


def _load_gold_verses(
    db_path: Path,
    *,
    sample: int,
    seed: int,
    split: str,
    heldout: tuple[int, int] | None,
    max_chars: int = MAX_SIDECAR_TEXT_CHARS,
) -> tuple[list[GoldVerse], sqlite3.Connection]:
    conn = _connect_readonly(db_path)
    clause, params = _heldout_clause(heldout, split)
    rows = conn.execute(
        "SELECT s.number, v.ayah_number, v.text_imlaei, v.id FROM verses v"
        " JOIN surahs s ON s.id = v.surah_id"
        " WHERE v.text_imlaei IS NOT NULL AND TRIM(v.text_imlaei) <> ''"
        f" AND LENGTH(v.text_imlaei) <= {MAX_SIDECAR_TEXT_CHARS}"
        " AND EXISTS (SELECT 1 FROM nahw_annotations n WHERE n.verse_id = v.id)"
        f"{_length_clause(max_chars)}{clause} ORDER BY s.number, v.ayah_number",
        params,
    ).fetchall()
    if heldout is not None or sample <= 0 or sample >= len(rows):
        selected = rows
    else:
        selected = sorted(random.Random(seed).sample(rows, sample), key=lambda row: (row[0], row[1]))

    verses: list[GoldVerse] = []
    for surah_number, ayah_number, text, verse_id in selected:
        token_rows = conn.execute(
            "SELECT w.position, w.text_uthmani, n.token_index, n.role, n.dep_type,"
            " n.head_index, n.head_surah_number, n.head_ayah_number, n.irab"
            " FROM words w JOIN nahw_annotations n ON n.word_id = w.id"
            " WHERE w.verse_id = ? ORDER BY w.position",
            (verse_id,),
        ).fetchall()
        tokens = tuple(
            TokenRecord(
                position=position,
                surah_number=surah_number,
                ayah_number=ayah_number,
                text=text_uthmani,
                role=role,
                dep_label=dep_type,
                head_index=head_index,
                head_surah_number=head_surah,
                head_ayah_number=head_ayah,
                irab=irab,
                token_index=token_index,
            )
            for position, text_uthmani, token_index, role, dep_type, head_index, head_surah, head_ayah, irab in token_rows
        )
        verses.append(GoldVerse(surah_number, ayah_number, text, tokens))
    return verses, conn


def dry_run(
    db_path: Path,
    *,
    sample: int,
    seed: int,
    split: str,
    heldout: tuple[int, int] | None,
    max_chars: int = MAX_SIDECAR_TEXT_CHARS,
) -> DryRunReport:
    verses, conn = _load_gold_verses(
        db_path, sample=sample, seed=seed, split=split, heldout=heldout, max_chars=max_chars
    )
    try:
        errors: list[str] = []
        references: set[str] = set()
        for verse in verses:
            if verse.reference in references:
                errors.append(f"{verse.reference}: duplicate verse reference in sample")
            references.add(verse.reference)
            if not verse.tokens:
                errors.append(f"{verse.reference}: no gold annotations")
            positions = verse.token_indexes
            if list(positions) != list(range(1, len(positions) + 1)):
                errors.append(f"{verse.reference}: word positions are not contiguous from 1")
            for token in verse.tokens:
                base = f"{verse.reference} position {token.position}"
                if not (token.text or "").strip():
                    errors.append(f"{base}: missing gold word text")
                if not (token.role or "").strip() or not (token.dep_label or "").strip():
                    errors.append(f"{base}: missing gold role or dep_type")
                if token.token_index != token.position:
                    errors.append(
                        f"{base}: annotation token_index {token.token_index} != word position"
                    )
                if token.head_index is not None and token.head_index > 0:
                    if token.head_surah_number is None or token.head_ayah_number is None:
                        errors.append(f"{base}: head reference has no surah/ayah")
                        continue
                    resolved = conn.execute(
                        "SELECT 1 FROM verses v JOIN surahs s ON s.id = v.surah_id"
                        " WHERE s.number = ? AND v.ayah_number = ?",
                        (token.head_surah_number, token.head_ayah_number),
                    ).fetchone()
                    if resolved is None:
                        errors.append(
                            f"{base}: head {token.head_surah_number}:{token.head_ayah_number}"
                            " is not in the corpus"
                        )
                elif token.head_surah_number is not None or token.head_ayah_number is not None:
                    errors.append(f"{base}: sentinel head must not carry a surah/ayah")
        return DryRunReport(tuple(verses), tuple(errors))
    finally:
        conn.close()


def parse_verse(
    client: httpx.Client,
    base_url: str,
    text: str,
    parser: str,
    surah_number: int | None = None,
    ayah_number: int | None = None,
    timeout: float = SIDECAR_TIMEOUT_SECONDS,
) -> list[TokenRecord]:
    url = f"{base_url.rstrip('/')}/parse"
    try:
        response = client.post(url, json={"text": text}, timeout=timeout)
    except httpx.HTTPError as exc:
        raise EvaluationError(f"Nahw parser sidecar is unreachable: {exc}") from exc
    if response.status_code != 200:
        raise EvaluationError(
            f"Nahw parser sidecar returned HTTP {response.status_code}: {response.text[:200]}"
        )
    try:
        payload = response.json()
    except ValueError as exc:
        raise EvaluationError("Nahw parser sidecar returned a malformed response") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("tokens"), list):
        raise EvaluationError("Nahw parser sidecar returned a malformed response")
    raw_tokens = payload["tokens"]
    if not raw_tokens:
        raise EvaluationError("Nahw parser sidecar returned a malformed response: no tokens")

    tokens: list[TokenRecord] = []
    for position, raw in enumerate(raw_tokens, start=1):
        if not isinstance(raw, dict):
            raise EvaluationError("Nahw parser sidecar returned a malformed response")
        surface = raw.get("surface_form") or raw.get("form") or raw.get("text")
        dep = raw.get("dep_label") or raw.get("dep") or ""
        head = raw.get("head")
        if not isinstance(surface, str) or not surface.strip() or not isinstance(dep, str):
            raise EvaluationError("Nahw parser sidecar returned a malformed response")
        head_index = head if isinstance(head, int) and not isinstance(head, bool) else None
        tokens.append(
            TokenRecord(
                position=position,
                surah_number=surah_number,
                ayah_number=ayah_number,
                text=surface,
                dep_label=dep,
                head_index=head_index,
                head_surah_number=surah_number if head_index is not None and head_index > 0 else None,
                head_ayah_number=ayah_number if head_index is not None and head_index > 0 else None,
            )
        )
    return tokens


def _head_text(token: TokenRecord | None) -> str:
    if token is None or token.head_index is None:
        return ""
    if token.head_index <= 0:
        return str(token.head_index)
    return f"{token.head_surah_number or '?'}:{token.head_ayah_number or '?'}:{token.head_index}"


def _error_row(
    verse: GoldVerse,
    position: int,
    side: str,
    reason: str,
    gold: TokenRecord | None = None,
    predicted: TokenRecord | None = None,
) -> dict[str, Any]:
    gold_role = role_info(gold.role)[0] if gold is not None and gold.role else ""
    predicted_role = dep_label_to_role(predicted.dep_label).role_key if predicted is not None else ""
    return {
        "surah_number": verse.surah_number,
        "ayah_number": verse.ayah_number,
        "position": position,
        "side": side,
        "reason": reason,
        "gold_text": gold.text if gold is not None else "",
        "predicted_text": predicted.text if predicted is not None else "",
        "gold_role_key": gold_role,
        "predicted_role_key": predicted_role,
        "gold_dep_label": gold.dep_label if gold is not None else "",
        "predicted_dep_label": predicted.dep_label if predicted is not None else "",
        "gold_head": _head_text(gold),
        "predicted_head": _head_text(predicted),
        "gold_irab": gold.irab if gold is not None else "",
        "predicted_irab": predicted.irab if predicted is not None else "",
    }


def evaluate_verses(
    verses: Sequence[GoldVerse],
    client: httpx.Client,
    base_url: str,
    parser: str,
    timeout: float = SIDECAR_TIMEOUT_SECONDS,
) -> EvaluationResult:
    pairs: list[AlignedPair] = []
    skipped: list[SkippedToken] = []
    error_rows: list[dict[str, Any]] = []
    for verse in verses:
        predicted_tokens = parse_verse(
            client, base_url, verse.text, parser, verse.surah_number, verse.ayah_number, timeout
        )
        alignment = align_tokens(list(verse.tokens), predicted_tokens)
        pairs.extend(alignment.pairs)
        skipped.extend(alignment.skipped)
        for item in alignment.skipped:
            error_rows.append(
                _error_row(verse, item.position, item.side, item.reason)
            )
        for pair in alignment.pairs:
            gold, predicted = pair.gold, pair.predicted
            reasons: list[str] = []
            role = score_role(gold, predicted)
            if not role.role_agreement:
                reasons.append("role_key")
            if not role.raw_agreement:
                reasons.append("dep_label")
            if not score_head(gold, predicted):
                reasons.append("head")
            if predicted.irab is not None and gold.irab != predicted.irab:
                reasons.append("irab")
            if (gold.text or "").strip() != (predicted.text or "").strip():
                reasons.append("surface")
            if reasons:
                error_rows.append(
                    _error_row(verse, gold.position, "pair", ",".join(reasons), gold, predicted)
                )
    summary = summarize(Alignment(tuple(pairs), tuple(skipped)))
    return EvaluationResult(summary, tuple(error_rows), len(verses), parser)


def _parse_surah_range(value: str | None, arg_parser: argparse.ArgumentParser) -> tuple[int, int] | None:
    if value is None:
        return None
    try:
        low_text, high_text = value.split("-", 1)
        low, high = int(low_text), int(high_text)
    except ValueError:
        arg_parser.error("--heldout-surahs expects LOW-HIGH, e.g. 100-114")
    if not 1 <= low <= high <= 114:
        arg_parser.error("--heldout-surahs must satisfy 1 <= LOW <= HIGH <= 114")
    return low, high


def _out_fraction(label: str, correct: int, total: int, accuracy: float | None) -> str:
    if total == 0 or accuracy is None:
        return f"{label}: not measured ({correct}/{total})"
    return f"{label}: {correct}/{total} = {accuracy:.3f}"


def main(argv: list[str] | None = None) -> None:
    started = time.time()
    arg_parser = argparse.ArgumentParser(
        description="Nahw role/head accuracy against the EQTB gold corpus (sidecar only)."
    )
    arg_parser.add_argument("--db", default=str(DEFAULT_DB), help="read-only corpus sqlite path")
    arg_parser.add_argument("--sample", type=int, default=1000, help="number of verses to sample")
    arg_parser.add_argument("--seed", type=int, default=42)
    arg_parser.add_argument("--parser", choices=("camelparser2.0", "farasa"), default="camelparser2.0")
    arg_parser.add_argument("--split", choices=("all", "test"), default="all")
    arg_parser.add_argument("--heldout-surahs", metavar="LOW-HIGH", default=None)
    arg_parser.add_argument(
        "--max-chars",
        type=int,
        default=MAX_SIDECAR_TEXT_CHARS,
        help="extra verse-length cap for resource-constrained runs (default: sidecar limit 500)",
    )
    arg_parser.add_argument("--dry-run", action="store_true", help="validate the sample without a parser")
    arg_parser.add_argument("--out", default=str(DEFAULT_OUT), help="per-token disagreement CSV")
    arg_parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="run report directory")
    arg_parser.add_argument(
        "--timeout",
        type=float,
        default=SIDECAR_TIMEOUT_SECONDS,
        help="seconds allowed per sidecar /parse call (default: 300)",
    )
    args = arg_parser.parse_args(argv)

    if not 1 <= args.max_chars <= MAX_SIDECAR_TEXT_CHARS:
        arg_parser.error(f"--max-chars must be between 1 and {MAX_SIDECAR_TEXT_CHARS}")
    heldout = _parse_surah_range(args.heldout_surahs, arg_parser)
    db_path = Path(args.db)
    report = dry_run(
        db_path,
        sample=args.sample,
        seed=args.seed,
        split=args.split,
        heldout=heldout,
        max_chars=args.max_chars,
    )
    split_name = (
        f"held-out surahs {heldout[0]}-{heldout[1]}"
        if heldout
        else "even-numbered surahs" if args.split == "test" else "all surahs"
    )
    print(f"db: {db_path} (read-only)")
    print(
        f"split: {split_name}; seed: {args.seed}; max chars: {args.max_chars}; "
        f"sampled verses: {len(report.verses)}"
    )
    for error in report.errors[:20]:
        print(f"validation error: {error}")
    if len(report.errors) > 20:
        print(f"validation errors: {len(report.errors)} total (first 20 shown)")
    if not report.valid:
        raise SystemExit("dry-run validation failed; no evaluation was run")
    if args.dry_run:
        for verse in report.verses[:20]:
            print(f"  {verse.reference}: {len(verse.tokens)} gold tokens")
        if len(report.verses) > 20:
            print(f"  ... {len(report.verses) - 20} more verses")
        print("dry run OK: every sampled reference, position and head resolves in the corpus")
        return

    settings = get_settings()
    base_url = (
        settings.nahw_farasa_parser_url if args.parser == "farasa" else settings.nahw_parser_url
    )
    print(f"parser: {args.parser} via sidecar /parse at {base_url}")
    print("corpus-first /api/v1/nahw/parse is never called (it would return gold text)")
    with httpx.Client(timeout=args.timeout) as client:
        result = evaluate_verses(report.verses, client, base_url, args.parser, args.timeout)
    summary = result.summary
    print(f"verses evaluated: {result.verses_evaluated}")
    print(f"aligned tokens: {summary.aligned_pairs}")
    print(_out_fraction("role_key agreement", summary.role_correct, summary.role_total, summary.role_accuracy))
    print(_out_fraction("raw dep_label agreement", summary.raw_correct, summary.raw_total, summary.raw_accuracy))
    print(_out_fraction("head agreement", summary.head_correct, summary.head_total, summary.head_accuracy))
    print(_out_fraction("irab agreement", summary.irab_correct, summary.irab_total, summary.irab_accuracy))
    print(
        f"skipped tokens: {summary.skipped_tokens} "
        f"({summary.skipped_gold_tokens} gold, {summary.extra_predicted_tokens} extra parser); "
        f"surface mismatches: {summary.surface_mismatches}; "
        f"disagreement rows: {len(result.error_rows)}"
    )
    print(f"elapsed: {time.time() - started:.1f}s")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=ERROR_FIELDS)
        writer.writeheader()
        writer.writerows(result.error_rows)
    print(f"disagreements written to {out_path}: {len(result.error_rows)} rows")

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    suffix = f"{args.parser.replace('.', '-')}-seed{args.seed}-{args.split}-max{args.max_chars}"
    if heldout:
        suffix += f"-heldout{heldout[0]}-{heldout[1]}"
    report_data: dict[str, Any] = {
        "db": str(db_path),
        "parser": args.parser,
        "seed": args.seed,
        "sample": args.sample,
        "max_chars": args.max_chars,
        "split": split_name,
        "command": " ".join(sys.argv),
        "summary": summary.__dict__,
        "error_rows": len(result.error_rows),
    }
    json_path = out_dir / f"nahw-{suffix}.json"
    json_path.write_text(json.dumps(report_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        f"# Nahw baseline: {args.parser}",
        "",
        f"- db: `{db_path}` (read-only)",
        f"- split: {split_name}",
        f"- seed: {args.seed}; requested verses: {args.sample}; max chars: {args.max_chars}",
        f"- sidecar: `{base_url}/parse` (corpus-first endpoint not used)",
        f"- role_key agreement: {_out_fraction('', summary.role_correct, summary.role_total, summary.role_accuracy)}",
        f"- raw dep_label agreement: {_out_fraction('', summary.raw_correct, summary.raw_total, summary.raw_accuracy)}",
        f"- head agreement: {_out_fraction('', summary.head_correct, summary.head_total, summary.head_accuracy)}",
        f"- irab agreement: {_out_fraction('', summary.irab_correct, summary.irab_total, summary.irab_accuracy)}",
        f"- skipped tokens: {summary.skipped_tokens}; surface mismatches: {summary.surface_mismatches}",
        f"- disagreement rows: {len(result.error_rows)} (see `{out_path}`)",
        f"- elapsed: {time.time() - started:.1f}s",
        "",
    ]
    md_path = out_dir / f"nahw-{suffix}.md"
    md_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"run report written to {md_path} and {json_path}")


if __name__ == "__main__":
    main()
