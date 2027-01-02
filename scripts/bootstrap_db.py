"""Fill an empty Jawhar database (local or Supabase) with all reference data.

Runs every ingest / backfill / seed script in the order they depend on each
other, after checking that the corpus files actually exist (the individual
ingest scripts only *warn* about missing files and quietly load nothing).

Usage (from the ``backend`` folder):

    export DATABASE_URL='postgresql+asyncpg://...'   # same value as on Render
    uv run python ../scripts/bootstrap_db.py              # seed what is missing
    uv run python ../scripts/bootstrap_db.py --status     # only print counts
    uv run python ../scripts/bootstrap_db.py --force      # re-run every step
    uv run python ../scripts/bootstrap_db.py --if-empty   # for Render builds:
        # never fails the build; seeds only when the Quran tables are empty
        # and the corpus files are present.

Every step is idempotent (existing rows are skipped), so re-running is safe.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
SCRIPTS_DIR = ROOT_DIR / "scripts"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import text  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.session import engine  # noqa: E402

EXPECTED_VERSES = 6236

# Each entry: list of acceptable file names (first one found wins).
REQUIRED_FILES: dict[str, list[str]] = {
    "Uthmani text": ["quran-uthmani.txt"],
    "Imlaei text": ["quran-imlaei.txt"],
    "English translation": ["translation-en.txt"],
    "Urdu translation": ["translation-ur.txt"],
    "QAC morphology": ["morphology.tsv", "quranic-corpus-morphology-0.4.txt"],
    "EQTB treebank": ["Quranic.csv", "eqtb.csv", "Quranic.tsv"],
}

COUNT_TABLES = ["surahs", "verses", "words", "nahw_annotations", "lessons", "lesson_words", "users", "decks"]


def find_corpus_dir(explicit: str | None) -> Path:
    """Pick the corpus folder.

    Takes: the ``--corpus-dir`` value, or None.
    Returns: the first folder among (explicit, <repo>/data/corpus,
    <repo>/backend/data/corpus) that exists; the repo-root one if none do.
    """
    candidates = [Path(explicit)] if explicit else []
    candidates += [ROOT_DIR / "data" / "corpus", BACKEND_DIR / "data" / "corpus"]
    for c in candidates:
        if c.is_dir() and any(c.iterdir()):
            return c.resolve()
    return candidates[0].resolve()


def missing_corpus_files(corpus_dir: Path) -> list[str]:
    """Check the corpus folder.

    Takes: the corpus folder path.
    Returns: human-readable descriptions of every required file that is absent
    (empty list when everything is there).
    """
    missing = []
    for label, names in REQUIRED_FILES.items():
        if not any((corpus_dir / n).is_file() for n in names):
            missing.append(f"{label}: {' or '.join(names)}")
    return missing


async def table_counts() -> dict[str, int]:
    """Count rows in the main reference tables.

    Takes: nothing (uses the app's configured DATABASE_URL).
    Returns: {table_name: row_count}; -1 for a table that does not exist.
    """
    counts: dict[str, int] = {}
    async with engine.connect() as conn:
        for table in COUNT_TABLES:
            try:
                counts[table] = (await conn.execute(text(f"SELECT COUNT(*) FROM {table}"))).scalar_one()
            except Exception:  # table missing -> migrations not applied
                await conn.rollback()
                counts[table] = -1
    await engine.dispose()
    return counts


def print_counts(counts: dict[str, int], title: str) -> None:
    """Print a small table of row counts. Takes: counts dict and a heading. Returns: None."""
    print(f"\n{title}")
    for table, n in counts.items():
        print(f"  {table:<18} {'(missing table)' if n < 0 else n}")


def run_step(script: str, *args: str) -> None:
    """Run one existing script with the current Python and environment.

    Takes: the script file name inside ``scripts/`` and extra CLI arguments.
    Returns: None; raises SystemExit with the script's exit code if it fails.
    """
    cmd = [sys.executable, str(SCRIPTS_DIR / script), *args]
    print(f"\n==> {script} {' '.join(args)}", flush=True)
    result = subprocess.run(cmd, cwd=BACKEND_DIR, env=os.environ.copy())
    if result.returncode != 0:
        raise SystemExit(f"Step failed: {script} (exit code {result.returncode})")


def describe_target() -> str:
    """Return the database host/name being written to, with the password hidden."""
    url = get_settings().database_url
    if url.startswith("sqlite"):
        return url
    parts = urlsplit(url)
    return f"{parts.hostname}:{parts.port or 5432}{parts.path}"


def main() -> None:
    """Parse arguments, check prerequisites, run the needed steps, print counts.

    Takes: command-line arguments (see module docstring).
    Returns: None; exits non-zero on failure unless ``--if-empty`` is set.
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--corpus-dir", default=None)
    parser.add_argument("--status", action="store_true", help="Only print table counts")
    parser.add_argument("--force", action="store_true", help="Run every step even if data exists")
    parser.add_argument("--if-empty", action="store_true", help="Build mode: never fail, skip when not needed")
    args = parser.parse_args()

    print(f"Target database: {describe_target()}")
    try:
        before = asyncio.run(table_counts())
    except Exception as exc:  # cannot connect at all
        if args.if_empty:
            print(f"bootstrap: cannot reach database ({exc}); skipping")
            return
        raise SystemExit(f"Cannot connect to the database: {exc}")
    print_counts(before, "Before:")
    if args.status:
        return

    if before["surahs"] < 0:
        msg = "Tables do not exist yet. Run `uv run alembic upgrade head` first."
        if args.if_empty:
            print(f"bootstrap: {msg} Skipping.")
            return
        raise SystemExit(msg)

    quran_done = before["verses"] >= EXPECTED_VERSES and before["words"] > 0
    lessons_done = before["lessons"] > 0

    if args.if_empty and quran_done and lessons_done:
        print("bootstrap: database already seeded; nothing to do")
        return

    corpus_dir = find_corpus_dir(args.corpus_dir)
    need_quran = args.force or not quran_done
    if need_quran:
        missing = missing_corpus_files(corpus_dir)
        if missing:
            msg = f"Corpus folder {corpus_dir} is missing:\n  - " + "\n  - ".join(missing)
            if args.if_empty:
                print(f"bootstrap: {msg}\nSkipping seeding (deploy continues).")
                return
            raise SystemExit(msg)
        corpus = ["--corpus-dir", str(corpus_dir)]
        run_step("ingest_quran.py", *corpus)
        run_step("backfill_quran_metadata.py")
        run_step("backfill_word_translations.py", *corpus)
        run_step("ingest_nahw.py", *corpus)
        run_step("backfill_nahw_syntax.py", *corpus)
        run_step("seed_word_parts.py")

    if args.force or need_quran or not lessons_done:
        run_step("seed_lessons.py")
        run_step("seed_curriculum.py")

    if before["users"] > 0:
        run_step("seed_default_deck.py")  # gives existing users their starter deck

    after = asyncio.run(table_counts())
    print_counts(after, "After:")
    if after["verses"] < EXPECTED_VERSES:
        print(f"\nWARNING: only {after['verses']} of {EXPECTED_VERSES} verses loaded - check the log above.")
    else:
        print("\nDone. /api/v1/quran/surahs should now return total=114.")


if __name__ == "__main__":
    main()
