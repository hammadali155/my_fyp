"""Tests for the Farasa Nahw parser sidecar.

SAMPLE_CONLLX is a SYNTHETIC classic CoNLL-X fixture taken from the task
spec, NOT captured from a real RBGParserWrapper.jar run (real Farasa/QCRI
artifacts are not installed in this environment; see README.md). The real
ArabicRBGParser `classifySentences` output is a 10-field variant covered by
test_rbgparser_ten_field_variant; that fixture is also synthetic, modeled on
the upstream Java source, pending verification against a real captured run.
"""

from __future__ import annotations

import stat
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from app import FarasaParserAdapter, ParserError, create_app  # noqa: E402

SAMPLE_CONLLX = """1\tالطلاب\tطالب\tNOUN\tNOUN\t_\t2\tSBJ\t_\t_\n2\tيدرسون\tدرس\tVERB\tVERB\t_\t0\tROOT\t_\t_\n3\tالنحو\tنحو\tNOUN\tNOUN\t_\t2\tOBJ\t_\t_\n\n"""


def test_normalize_conllx_rows():
    adapter = FarasaParserAdapter.__new__(FarasaParserAdapter)
    tokens = adapter._tokens_from_conllx(SAMPLE_CONLLX)
    assert tokens[0]["surface_form"] == "الطلاب"
    assert tokens[0]["dep_label"] == "SBJ"
    assert tokens[1]["head"] == 0
    assert tokens[1]["dep_label"] == "ROOT"


def test_normalize_conllx_rows_full_shape():
    adapter = FarasaParserAdapter.__new__(FarasaParserAdapter)
    tokens = adapter._tokens_from_conllx(SAMPLE_CONLLX)
    assert len(tokens) == 3
    assert tokens[0] == {
        "surface_form": "الطلاب",
        "lemma": "طالب",
        "pos": "NOUN",
        "dep_label": "SBJ",
        "head": 2,
        "features": None,
        "sentence_index": 0,
    }
    assert tokens[2]["dep_label"] == "OBJ"
    assert tokens[2]["head"] == 2


def test_pos_prefers_postag_and_falls_back_to_cpostag():
    adapter = FarasaParserAdapter.__new__(FarasaParserAdapter)
    tokens = adapter._tokens_from_conllx(
        "1\tكلمة\tلمة\tNOM\tNOUN\t_\t0\tROOT\n"
        "1\tكلمة\tلمة\tNOM\t_\t_\t0\tROOT\n"
    )
    assert tokens[0]["pos"] == "NOUN"
    assert tokens[1]["pos"] == "NOM"


def test_features_from_feats_when_not_underscore():
    adapter = FarasaParserAdapter.__new__(FarasaParserAdapter)
    tokens = adapter._tokens_from_conllx("1\tكلمة\tلمة\tN\tN\tdet=n|gen=m|num=s\t0\tROOT\n")
    assert tokens[0]["features"] == "det=n|gen=m|num=s"
    underscore = adapter._tokens_from_conllx("1\tكلمة\tلمة\tN\tN\t_\t0\tROOT\n")
    assert underscore[0]["features"] is None


def test_unknown_dep_label_is_kept_raw_and_does_not_crash():
    adapter = FarasaParserAdapter.__new__(FarasaParserAdapter)
    tokens = adapter._tokens_from_conllx("1\tكلمة\tلمة\tN\tN\t_\t0\tSOME_WEIRD_LABEL\n")
    assert tokens[0]["dep_label"] == "SOME_WEIRD_LABEL"


def test_blank_lines_are_sentence_boundaries():
    adapter = FarasaParserAdapter.__new__(FarasaParserAdapter)
    conllx = (
        "1\tكلمة\tلمة\tN\tN\t_\t0\tROOT\n"
        "\n"
        "1\tأخرى\tأخرى\tN\tN\t_\t0\tROOT\n"
        "2\tكلمة\tلمة\tN\tN\t_\t1\tMOD\n"
        "\n"
    )
    tokens = adapter._tokens_from_conllx(conllx)
    assert [t["sentence_index"] for t in tokens] == [0, 1, 1]


def test_extra_conllx_columns_are_ignored():
    adapter = FarasaParserAdapter.__new__(FarasaParserAdapter)
    tokens = adapter._tokens_from_conllx(SAMPLE_CONLLX)
    assert tokens[0]["head"] == 2


def test_rbgparser_ten_field_variant():
    adapter = FarasaParserAdapter.__new__(FarasaParserAdapter)
    tokens = adapter._tokens_from_conllx(
        "1\tالطلاب\tطالب\tN\tN\tdet=n\tgen=m\tnum=p\t2\tSBJ\n"
        "2\tيدرسون\tدرس\tV\tV\tdet=n\tgen=m\tnum=p\t0\tROOT\n"
    )
    assert tokens[0]["surface_form"] == "الطلاب"
    assert tokens[0]["lemma"] == "طالب"
    assert tokens[0]["pos"] == "N"
    assert tokens[0]["dep_label"] == "SBJ"
    assert tokens[0]["head"] == 2
    assert tokens[0]["features"] == "det=n|gen=m|num=p"
    assert tokens[1]["head"] == 0
    assert tokens[1]["dep_label"] == "ROOT"


@pytest.mark.parametrize("bad", ["", "   \n\n", "\n\n\n"])
def test_empty_output_raises_parser_error(bad):
    adapter = FarasaParserAdapter.__new__(FarasaParserAdapter)
    with pytest.raises(ParserError):
        adapter._tokens_from_conllx(bad)


@pytest.mark.parametrize(
    "bad_row",
    [
        "1\tكلمة\tلمة",
        "1\tكلمة\tلمة\tN\tN\t_\t0",
        "X\tكلمة\tلمة\tN\tN\t_\t0\tROOT",
        "1\tكلمة\tلمة\tN\tN\t_\tX\tSBJ",
        "1\tكلمة\tلمة\tN\tN\t_\t_\tSBJ",
        "1\t\tلمة\tN\tN\t_\t0\tROOT",
        "1\tكلمة\tلمة\tN\tN\t_\t0\tROOT\n2\tسيء\tسيء",
    ],
)
def test_malformed_output_raises_parser_error(bad_row):
    adapter = FarasaParserAdapter.__new__(FarasaParserAdapter)
    with pytest.raises(ParserError):
        adapter._tokens_from_conllx(bad_row + "\n")


class FakeAdapter:
    parser_name = "farasa"

    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error

    def parse(self, text):
        if self.error:
            raise ParserError(self.error)
        return self.result


def make_client(adapter):
    from fastapi.testclient import TestClient

    return TestClient(create_app(adapter=adapter, warmup=False))


def test_parse_endpoint_returns_tokens():
    adapter = FakeAdapter(
        result=[
            {
                "surface_form": "الطلاب",
                "lemma": "طالب",
                "pos": "NOUN",
                "dep_label": "SBJ",
                "head": 2,
                "features": None,
                "sentence_index": 0,
            },
            {
                "surface_form": "يدرسون",
                "lemma": "درس",
                "pos": "VERB",
                "dep_label": "ROOT",
                "head": 0,
                "features": None,
                "sentence_index": 0,
            },
        ]
    )
    response = make_client(adapter).post("/parse", json={"text": "الطلاب يدرسون"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["parser"] == "farasa"
    assert [t["dep_label"] for t in payload["tokens"]] == ["SBJ", "ROOT"]
    assert payload["tokens"][0]["lemma"] == "طالب"
    assert payload["tokens"][0]["sentence_index"] == 0


def test_empty_text_is_rejected():
    response = make_client(FakeAdapter(result=[])).post("/parse", json={"text": "   "})
    assert response.status_code == 422


def test_oversized_text_is_rejected():
    response = make_client(FakeAdapter(result=[])).post("/parse", json={"text": "ا" * 501})
    assert response.status_code == 422


def test_parser_failure_returns_502():
    response = make_client(FakeAdapter(error="java exploded")).post(
        "/parse", json={"text": "الطلاب يدرسون"}
    )
    assert response.status_code == 502


def test_empty_parse_returns_502():
    response = make_client(FakeAdapter(result=[])).post("/parse", json={"text": "الطلاب يدرسون"})
    assert response.status_code == 502


def test_health_reports_ok_without_crashing():
    response = make_client(FakeAdapter(result=[])).get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["parser"] == "farasa"
    assert "loaded" in body
    assert "error" in body


def test_health_reports_loaded_for_adapter_without_check_ready():
    response = make_client(FakeAdapter(result=[])).get("/health")
    assert response.status_code == 200
    assert response.json()["loaded"] is True
    assert response.json()["error"] is None


def test_health_reports_not_loaded_when_jar_missing(tmp_path):
    adapter = FarasaParserAdapter(jar_path=tmp_path / "nope.jar", java_bin="java")
    response = make_client(adapter).get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["loaded"] is False
    assert body["error"]


def test_adapter_defaults_and_env(monkeypatch, tmp_path):
    monkeypatch.setenv("FARASA_JAR_PATH", str(tmp_path / "RBGParserWrapper.jar"))
    monkeypatch.setenv("FARASA_TIMEOUT_SECONDS", "12.5")
    adapter = FarasaParserAdapter()
    assert adapter.jar_path == tmp_path / "RBGParserWrapper.jar"
    assert adapter.timeout_seconds == 12.5
    assert adapter.java_bin == "java"


def test_missing_jar_raises_parser_error(tmp_path):
    adapter = FarasaParserAdapter(jar_path=tmp_path / "missing.jar")
    with pytest.raises(ParserError):
        adapter.parse("الطلاب يدرسون")


def _write_fake_java(tmp_path: Path, body: str) -> Path:
    script = tmp_path / "fake-java"
    script.write_text(body, encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return script


def test_parse_runs_java_cli_and_normalizes_output(tmp_path):
    jar = tmp_path / "RBGParserWrapper.jar"
    jar.write_bytes(b"")
    fake_java = _write_fake_java(
        tmp_path,
        "#!/bin/sh\n"
        'out=""\n'
        "while [ $# -gt 0 ]; do\n"
        '  if [ "$1" = "-o" ]; then out="$2"; shift 2; else shift; fi\n'
        "done\n"
        "printf '1\\tالطلاب\\tطالب\\tN\\tN\\t_\\t2\\tSBJ\\t_\\t_\\n"
        "2\\tيدرسون\\tدرس\\tV\\tV\\t_\\t0\\tROOT\\t_\\t_\\n\\n' > \"$out\"\n",
    )
    adapter = FarasaParserAdapter(jar_path=jar, java_bin=str(fake_java), work_dir=tmp_path)
    tokens = adapter.parse("الطلاب يدرسون النحو")
    assert [t["surface_form"] for t in tokens] == ["الطلاب", "يدرسون"]
    assert tokens[1]["head"] == 0
    assert tokens[1]["dep_label"] == "ROOT"


def test_nonzero_java_exit_raises_parser_error(tmp_path):
    jar = tmp_path / "RBGParserWrapper.jar"
    jar.write_bytes(b"")
    fake_java = _write_fake_java(tmp_path, "#!/bin/sh\nexit 3\n")
    adapter = FarasaParserAdapter(jar_path=jar, java_bin=str(fake_java), work_dir=tmp_path)
    with pytest.raises(ParserError):
        adapter.parse("الطلاب يدرسون")


def test_missing_output_file_raises_parser_error(tmp_path):
    jar = tmp_path / "RBGParserWrapper.jar"
    jar.write_bytes(b"")
    fake_java = _write_fake_java(tmp_path, "#!/bin/sh\nexit 0\n")
    adapter = FarasaParserAdapter(jar_path=jar, java_bin=str(fake_java), work_dir=tmp_path)
    with pytest.raises(ParserError):
        adapter.parse("الطلاب يدرسون")


def test_malformed_java_output_raises_parser_error(tmp_path):
    jar = tmp_path / "RBGParserWrapper.jar"
    jar.write_bytes(b"")
    fake_java = _write_fake_java(
        tmp_path,
        "#!/bin/sh\n"
        'out=""\n'
        "while [ $# -gt 0 ]; do\n"
        '  if [ "$1" = "-o" ]; then out="$2"; shift 2; else shift; fi\n'
        "done\n"
        "printf 'this is not conllx output\\n' > \"$out\"\n",
    )
    adapter = FarasaParserAdapter(jar_path=jar, java_bin=str(fake_java), work_dir=tmp_path)
    with pytest.raises(ParserError):
        adapter.parse("الطلاب يدرسون")


def test_real_parser_smoke():
    jar_path = Path(os_environ_farasa_jar()) if os_environ_farasa_jar() else None
    if jar_path is None or not jar_path.is_file():
        pytest.skip(
            "real Farasa/RBGParser smoke test skipped: RBGParserWrapper.jar not installed; "
            "set FARASA_JAR_PATH to a locally downloaded/built jar (QCRI registration + manual "
            "FarasaSegmenterJar.jar/FarasaPOSJar.jar/arabic.model.farasa.107 required); "
            "see README.md. Not a passing integration claim."
        )
    adapter = FarasaParserAdapter(jar_path=jar_path, java_bin=os_environ_java_bin())
    tokens = adapter.parse("الطلاب يدرسون النحو")
    assert len(tokens) >= 1
    assert any(t["dep_label"].upper() in {"ROOT", "---", "--"} for t in tokens)


def os_environ_farasa_jar() -> str | None:
    import os

    return os.environ.get("FARASA_JAR_PATH")


def os_environ_java_bin() -> str:
    import os

    return os.environ.get("JAVA_BIN", "java")
