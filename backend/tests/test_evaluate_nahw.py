from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path
from typing import Any

import httpx
import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
SCRIPT_PATH = ROOT_DIR / "scripts" / "evaluate_nahw.py"


def _load_evaluate_nahw() -> Any:
    spec = importlib.util.spec_from_file_location("evaluate_nahw", SCRIPT_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {SCRIPT_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


evaluate_nahw = _load_evaluate_nahw()


def _gold(
    position: int,
    *,
    text: str = "بِسْمِ",
    role: str | None = "فاعل",
    dep_label: str | None = "subj",
    head_index: int | None = 2,
    head_surah_number: int | None = 1,
    head_ayah_number: int | None = 1,
    irab: str | None = "مرفوع",
) -> Any:
    return evaluate_nahw.TokenRecord(
        position=position,
        surah_number=1,
        ayah_number=1,
        text=text,
        role=role,
        dep_label=dep_label,
        head_index=head_index,
        head_surah_number=head_surah_number,
        head_ayah_number=head_ayah_number,
        irab=irab,
    )


def test_align_tokens_reports_missing_predicted_token() -> None:
    gold = [_gold(1), _gold(2), _gold(3)]
    predicted = [
        evaluate_nahw.TokenRecord(position=1, dep_label="subj"),
        evaluate_nahw.TokenRecord(position=2, dep_label="obj"),
    ]

    alignment = evaluate_nahw.align_tokens(gold, predicted)

    assert [pair.gold.position for pair in alignment.pairs] == [1, 2]
    assert [pair.predicted.position for pair in alignment.pairs] == [1, 2]
    assert len(alignment.skipped) == 1
    assert alignment.skipped[0].position == 3
    assert "missing" in alignment.skipped[0].reason


def test_align_tokens_reports_extra_predicted_token() -> None:
    alignment = evaluate_nahw.align_tokens(
        [_gold(1)], [evaluate_nahw.TokenRecord(position=1), evaluate_nahw.TokenRecord(position=2)]
    )

    assert len(alignment.pairs) == 1
    assert alignment.skipped[0].position == 2
    assert "no gold" in alignment.skipped[0].reason


def test_score_role_maps_parser_dep_label_to_canonical_key() -> None:
    gold = _gold(1, role="فاعل", dep_label="subj")
    predicted = evaluate_nahw.TokenRecord(position=1, dep_label="Subj")

    score = evaluate_nahw.score_role(gold, predicted)

    assert score.gold_key == "subject"
    assert score.predicted_key == "subject"
    assert score.role_agreement is True
    assert score.raw_agreement is True


def test_raw_dep_agreement_is_reported_separately_from_role_key() -> None:
    gold = _gold(1, role="مضاف إليه", dep_label="poss")

    score = evaluate_nahw.score_role(gold, evaluate_nahw.TokenRecord(position=1, dep_label="IDF"))

    assert score.role_agreement is True
    assert score.raw_agreement is False


def test_score_head_uses_sentinels_not_numeric_adjacency() -> None:
    no_head = _gold(1, head_index=-1, head_surah_number=None, head_ayah_number=None)
    elided = _gold(1, head_index=0, head_surah_number=None, head_ayah_number=None)
    real_head = _gold(1, head_index=2)

    assert evaluate_nahw.score_head(no_head, evaluate_nahw.TokenRecord(position=1, head_index=1)) is False
    assert evaluate_nahw.score_head(no_head, evaluate_nahw.TokenRecord(position=1, head_index=-1)) is True
    assert evaluate_nahw.score_head(elided, evaluate_nahw.TokenRecord(position=1, head_index=1)) is False
    assert evaluate_nahw.score_head(elided, evaluate_nahw.TokenRecord(position=1, head_index=0)) is True
    assert evaluate_nahw.score_head(real_head, evaluate_nahw.TokenRecord(position=1, head_index=2)) is True
    assert evaluate_nahw.score_head(real_head, evaluate_nahw.TokenRecord(position=1, head_index=1)) is False


def test_score_head_compares_full_cross_verse_reference() -> None:
    gold = _gold(1, head_index=3, head_surah_number=2, head_ayah_number=5)
    same_verse = evaluate_nahw.TokenRecord(
        position=1, surah_number=1, ayah_number=1, head_index=3
    )
    other_verse = evaluate_nahw.TokenRecord(
        position=1, surah_number=2, ayah_number=5, head_index=3
    )

    assert evaluate_nahw.score_head(gold, same_verse) is False
    assert evaluate_nahw.score_head(gold, other_verse) is True


def test_summarize_reports_counts_and_unmeasured_irab() -> None:
    pairs = [
        evaluate_nahw.AlignedPair(
            _gold(1, irab="مرفوع"),
            evaluate_nahw.TokenRecord(position=1, dep_label="subj", head_index=2),
        ),
        evaluate_nahw.AlignedPair(
            _gold(2, role="مفعول به", dep_label="obj", irab="منصوب"),
            evaluate_nahw.TokenRecord(position=2, dep_label="SBJ", head_index=9),
        ),
    ]
    alignment = evaluate_nahw.Alignment(pairs=tuple(pairs), skipped=())

    summary = evaluate_nahw.summarize(alignment)

    assert summary.role_total == 2
    assert summary.role_correct == 1
    assert summary.role_accuracy == 0.5
    assert summary.raw_correct == 1
    assert summary.head_correct == 1
    assert summary.irab_total == 0
    assert summary.irab_accuracy is None
    assert summary.skipped_tokens == 0
    assert summary.surface_mismatches == 2


def _make_db(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE surahs (id INTEGER PRIMARY KEY, number INTEGER NOT NULL);
        CREATE TABLE verses (
            id INTEGER PRIMARY KEY,
            surah_id INTEGER NOT NULL,
            ayah_number INTEGER NOT NULL,
            text_uthmani TEXT,
            text_imlaei TEXT
        );
        CREATE TABLE words (
            id INTEGER PRIMARY KEY,
            verse_id INTEGER NOT NULL,
            position INTEGER NOT NULL,
            text_uthmani TEXT
        );
        CREATE TABLE nahw_annotations (
            id INTEGER PRIMARY KEY,
            verse_id INTEGER NOT NULL,
            word_id INTEGER,
            token_index INTEGER NOT NULL,
            role TEXT,
            dep_type TEXT,
            head_index INTEGER,
            head_surah_number INTEGER,
            head_ayah_number INTEGER,
            irab TEXT
        );
        INSERT INTO surahs (id, number) VALUES (1, 1), (2, 2);
        INSERT INTO verses (id, surah_id, ayah_number, text_uthmani, text_imlaei)
            VALUES (1, 1, 1, 'بِسْمِ ٱللَّهِ', 'بسم الله'), (2, 2, 1, 'قُلْ هُوَ', 'قل هو');
        INSERT INTO words (id, verse_id, position, text_uthmani)
            VALUES (1, 1, 1, 'بِسْمِ'), (2, 1, 2, 'ٱللَّهِ'), (3, 2, 1, 'قُلْ'), (4, 2, 2, 'هُوَ');
        INSERT INTO nahw_annotations
            (id, verse_id, word_id, token_index, role, dep_type, head_index,
             head_surah_number, head_ayah_number, irab)
            VALUES (1, 1, 1, 1, 'مجرور', 'gen', -1, NULL, NULL, 'مجرور'),
                   (2, 1, 2, 2, 'مضاف إليه', 'Poss', 1, 1, 1, 'مجرور'),
                   (3, 2, 3, 1, 'فاعل', 'subj', 2, 2, 1, 'مرفوع'),
                   (4, 2, 4, 2, 'خبر', 'pred', -1, NULL, NULL, 'مرفوع');
        """
    )
    conn.close()


def test_dry_run_validates_seeded_sample_against_corpus(tmp_path: Path) -> None:
    db = tmp_path / "corpus.db"
    _make_db(db)

    report = evaluate_nahw.dry_run(db, sample=1, seed=42, split="test", heldout=None)

    assert report.valid is True
    assert report.errors == ()
    assert len(report.verses) == 1
    assert (report.verses[0].surah_number, report.verses[0].ayah_number) == (2, 1)
    assert [token.position for token in report.verses[0].tokens] == [1, 2]

    conn = sqlite3.connect(db)
    conn.execute("UPDATE nahw_annotations SET token_index = 9 WHERE verse_id = 2 AND token_index = 1")
    conn.commit()
    conn.close()

    broken = evaluate_nahw.dry_run(db, sample=1, seed=42, split="test", heldout=None)
    assert broken.valid is False
    assert any("token_index" in error for error in broken.errors)


def test_dry_run_max_chars_caps_the_pool(tmp_path: Path) -> None:
    db = tmp_path / "corpus.db"
    _make_db(db)

    report = evaluate_nahw.dry_run(
        db, sample=10, seed=42, split="all", heldout=None, max_chars=4
    )

    assert report.valid is True
    assert report.verses == ()


def test_parser_unavailable_fails_closed() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(evaluate_nahw.EvaluationError, match="unreachable"):
        evaluate_nahw.parse_verse(client, "http://sidecar.test", "بسم الله", "camelparser2.0")


def test_parser_malformed_payload_fails_closed() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"tokens": []})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(evaluate_nahw.EvaluationError, match="malformed"):
        evaluate_nahw.parse_verse(client, "http://sidecar.test", "بسم الله", "farasa")


def test_evaluator_never_posts_to_the_corpus_parse_endpoint() -> None:
    paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        if "api/v1/nahw" in request.url.path:
            raise AssertionError("evaluation must not call the corpus-first parse endpoint")
        return httpx.Response(
            200,
            json={
                "parser": "camelparser2.0",
                "tokens": [
                    {"surface_form": "بِسْمِ", "dep_label": "subj", "head": 2},
                ],
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    verse = evaluate_nahw.GoldVerse(
        surah_number=1,
        ayah_number=1,
        text="بِسْمِ",
        tokens=(_gold(1, head_index=2),),
    )

    result = evaluate_nahw.evaluate_verses(
        [verse], client, "http://sidecar.test", "camelparser2.0"
    )

    assert paths == ["/parse"]
    assert result.summary.role_correct == 1
    assert result.summary.head_correct == 1
