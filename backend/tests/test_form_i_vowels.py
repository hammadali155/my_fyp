from __future__ import annotations

import importlib.util
from collections import Counter
from pathlib import Path

import pytest

from app.db.form_i_vowels import FORM_I_VOWELS

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "generate_form_i_vowels.py"
spec = importlib.util.spec_from_file_location("generate_form_i_vowels", SCRIPT)
assert spec and spec.loader
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)


@pytest.mark.parametrize(
    ("stem", "root", "aspect", "expected"),
    [
        ("samiEa", "smE", "PERF", "i"),
        ("yasomaEu", "smE", "IMPF", "a"),
        ("{kotubu", "ktb", "IMPV", "u"),
        ("yaquwlu", "qwl", "IMPF", "u"),
        ("qaAla", "qwl", "PERF", None),
        ("taDil~a", "Dll", "IMPF", "i"),
        ("mas~ato", "mss", "PERF", None),
        ("Dalalo", "Dll", "PERF", "a"),
        ("raDu", "rDw", "PERF", None),
        ("yarivu", "wrv", "IMPF", "i"),
        ("tawojalo", "wjl", "IMPF", None),
        ("taso_#alu", "s'l", "IMPF", "a"),
        ("yuEoraDu", "ErD", "IMPF", None),
        ("nuSibato", "nSb", "PERF", None),
        ("hayota", "hyt", "IMPV", None),
    ],
)
def test_middle_vowel_reads_corpus_stems(stem, root, aspect, expected):
    assert generator.middle_vowel(stem, root, aspect) == expected


def test_resolve_rejects_the_pairing_of_two_different_verbs():
    evidence = {"past": Counter("i"), "present": Counter("u"), "all": Counter()}
    assert generator.resolve(evidence) == (None, None)


def test_table_holds_only_classical_vowel_patterns():
    allowed = {("a", "a"), ("a", "i"), ("a", "u"), ("i", "a"), ("i", "i"), ("u", "u")}
    assert set(FORM_I_VOWELS.values()) <= allowed
    assert len(FORM_I_VOWELS) > 400
