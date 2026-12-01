from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from app import ParserError, create_app  # noqa: E402


class FakeAdapter:
    parser_name = "fake"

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
                "pos": "NOM",
                "dep_label": "SBJ",
                "head": 2,
                "features": "_",
            },
            {
                "surface_form": "يدرسون",
                "lemma": "درس",
                "pos": "VRB",
                "dep_label": "ROOT",
                "head": 0,
                "features": "_",
            },
        ]
    )
    response = make_client(adapter).post("/parse", json={"text": "الطلاب يدرسون"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["parser"] == "fake"
    assert [t["dep_label"] for t in payload["tokens"]] == ["SBJ", "ROOT"]
    assert payload["tokens"][0]["lemma"] == "طالب"


def test_empty_text_is_rejected():
    response = make_client(FakeAdapter(result=[])).post("/parse", json={"text": "   "})
    assert response.status_code == 422


def test_oversized_text_is_rejected():
    response = make_client(FakeAdapter(result=[])).post("/parse", json={"text": "ا" * 501})
    assert response.status_code == 422


def test_parser_failure_returns_502():
    response = make_client(FakeAdapter(error="model exploded")).post(
        "/parse", json={"text": "الطلاب يدرسون"}
    )
    assert response.status_code == 502


def test_empty_parse_returns_502():
    response = make_client(FakeAdapter(result=[])).post("/parse", json={"text": "الطلاب يدرسون"})
    assert response.status_code == 502


def test_health_reports_ok():
    response = make_client(FakeAdapter(result=[])).get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_catib_rows_are_normalized_for_learners():
    from app import _row_to_token

    root_row = (
        "1",
        "يدرسون",
        "درس",
        "V",
        "_",
        "ud=VERB|asp=i|vox=a|per=3|gen=m|num=p",
        "0",
        "---",
    )
    token = _row_to_token(root_row, 0)
    assert token["dep_label"] == "ROOT"
    assert token["pos"] == "VERB"
    assert token["head"] == 0
    assert token["sentence_index"] == 0

    subject_row = ("1", "الطلاب", "طالب", "N", "_", "ud=NOUN|gen=m|num=p", "2", "SBJ")
    assert _row_to_token(subject_row, 0)["dep_label"] == "SBJ"


def test_dependency_parser_is_reused_across_parses():
    from app import install_parser_cache

    class FakeParser:
        def __init__(self):
            self.calls = []

        def predict(self, data, **kwargs):
            self.calls.append((data, kwargs))
            return [["tree"]]

    class FakeVendorModule:
        def __init__(self):
            self.multiroot_calls = 0
            self.vendor_parse_calls = 0

        def enable_multiroot_decoding(self, parser):
            self.multiroot_calls += 1

        def parse(self, *args, **kwargs):
            self.vendor_parse_calls += 1
            raise AssertionError("the vendor parse() must not reload the model")

    parser = FakeParser()
    vendor = FakeVendorModule()

    install_parser_cache(vendor, parser)

    assert vendor.parse([[("كتب", "كتب", "V")]], "/model", multiroot=True) == [["tree"]]
    assert vendor.parse([[("درس", "درس", "V")]], "/model", multiroot=True) == [["tree"]]
    assert vendor.multiroot_calls == 1
    assert vendor.vendor_parse_calls == 0
    assert len(parser.calls) == 2
    assert parser.calls[0][1] == {"verbose": False, "tree": True, "proj": True}


def test_real_parser_smoke():
    vendor = Path(__file__).parent / "vendor" / "camel_parser"
    if not vendor.exists():
        pytest.skip("CamelParser vendor checkout not installed; run setup.sh")

    from app import NahwParserAdapter

    tokens = NahwParserAdapter().parse("الطلابُ يدرسون")
    assert len(tokens) >= 2
    assert any(t["surface_form"].startswith("الطلاب") for t in tokens)
    assert any(t["dep_label"] == "SBJ" for t in tokens)
    assert any(t["dep_label"] in {"ROOT", "PRD"} for t in tokens)
