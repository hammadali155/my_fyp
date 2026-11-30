from __future__ import annotations

import argparse
import csv
import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

MATURE_INTERVAL_DAYS = 21


@dataclass
class SRSRetentionReport:
    min_days: int
    target: float
    total_reviews: int
    mature_reviews: int
    successful_mature_reviews: int
    retention: float | None
    meets_target: bool | None
    sample_size_sufficient: bool
    note: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "min_days": self.min_days,
            "target": self.target,
            "total_reviews": self.total_reviews,
            "mature_reviews": self.mature_reviews,
            "successful_mature_reviews": self.successful_mature_reviews,
            "retention": self.retention,
            "meets_target": self.meets_target,
            "sample_size_sufficient": self.sample_size_sufficient,
            "note": self.note,
        }


def compute_mature_retention(
    rows: list[dict[str, Any]], *, min_days: int = 30, target: float = 0.80
) -> SRSRetentionReport:
    mature = [
        r
        for r in rows
        if not bool(r.get("undone"))
        and int(r.get("previous_interval_days") or 0) >= MATURE_INTERVAL_DAYS
    ]
    mature_reviews = len(mature)
    successful = sum(1 for r in mature if int(r.get("rating") or 0) >= 2)
    retention = (successful / mature_reviews) if mature_reviews else None
    sufficient = mature_reviews >= min_days
    meets_target = (retention >= target) if (retention is not None and sufficient) else None
    if mature_reviews == 0:
        note = "No mature reviews (previous_interval_days >= 21) found; retention cannot be claimed."
    elif not sufficient:
        note = (
            f"Only {mature_reviews} mature reviews found; fewer than min_days={min_days}. "
            "Report is descriptive only."
        )
    else:
        note = "Mature-card retention computed from review logs."
    return SRSRetentionReport(
        min_days=min_days,
        target=target,
        total_reviews=len(rows),
        mature_reviews=mature_reviews,
        successful_mature_reviews=successful,
        retention=retention,
        meets_target=meets_target,
        sample_size_sufficient=sufficient,
        note=note,
    )


def load_rows(db_path: Path) -> list[dict[str, Any]]:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT id, card_id, user_id, rating, previous_interval_days, new_interval_days,
                   reviewed_at, COALESCE(undone, 0) AS undone
            FROM srs_review_logs
            ORDER BY reviewed_at ASC, id ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def write_reports(report: SRSRetentionReport, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = report.as_dict()
    payload["generated_at"] = datetime.now(UTC).isoformat()
    (out_dir / "srs-retention.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    with (out_dir / "srs-retention.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(payload.keys()))
        writer.writeheader()
        writer.writerow(payload)


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate mature SRS retention from review logs.")
    parser.add_argument("--db", required=True, help="Path to SQLite database")
    parser.add_argument("--min-days", type=int, default=30)
    parser.add_argument("--target", type=float, default=0.80)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()

    rows = load_rows(Path(args.db))
    report = compute_mature_retention(rows, min_days=args.min_days, target=args.target)
    write_reports(report, Path(args.out_dir))
    print(json.dumps(report.as_dict(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
