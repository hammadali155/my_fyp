from __future__ import annotations

import unicodedata

import pytest

from app.services.conjugation_service import DISCLAIMER, conjugate_root

SOUND = "كتب"


def _norm(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _table(result: dict, tense: str, voice: str) -> dict:
    return next(t for t in result["tables"] if t["tense"] == tense and t["voice"] == voice)


def _form(result: dict, tense: str, voice: str, pronoun: str) -> str | None:
    form = next(
        row["form"] for row in _table(result, tense, voice)["rows"] if row["pronoun"] == pronoun
    )
    return _norm(form) if form else form


def test_sound_form_i_full_table():
    result = conjugate_root(SOUND, 1)
    assert result["supported"] is True
    assert result["root_type"] == "sound"
    assert result["verified"] is False
    assert result["disclaimer"] == DISCLAIMER
    assert len(_table(result, "past", "active")["rows"]) == 13
    assert len(_table(result, "present", "active")["rows"]) == 13
    assert len(_table(result, "imperative", "active")["rows"]) == 5

    assert _form(result, "past", "active", "هُوَ") == "كَتَبَ"
    assert _form(result, "past", "active", "أَنَا") == "كَتَبْتُ"
    assert _form(result, "present", "active", "هُوَ") == "يَكْتُبُ"
    assert _form(result, "present", "active", "أَنْتِ") == "تَكْتُبِينَ"
    assert _form(result, "past", "passive", "هُوَ") == "كُتِبَ"
    assert _form(result, "present", "passive", "هُوَ") == "يُكْتَبُ"
    assert _form(result, "imperative", "active", "أَنْتَ") == "اُكْتُبْ"


def test_sound_form_ii_and_iv():
    form2 = conjugate_root(SOUND, 2)
    assert _form(form2, "past", "active", "هُوَ") == "كَتَّبَ"
    assert _form(form2, "present", "active", "هُوَ") == "يُكَتِّبُ"
    assert _form(form2, "past", "passive", "هُوَ") == "كُتِّبَ"
    assert _form(form2, "present", "passive", "هُوَ") == "يُكَتَّبُ"
    assert _form(form2, "imperative", "active", "أَنْتَ") == "كَتِّبْ"

    form4 = conjugate_root(SOUND, 4)
    assert _form(form4, "past", "active", "هُوَ") == "أَكْتَبَ"
    assert _form(form4, "present", "active", "هُوَ") == "يُكْتِبُ"
    assert _form(form4, "imperative", "active", "أَنْتَ") == "أَكْتِبْ"


def test_hollow_form_i():
    result = conjugate_root("قول", 1)
    assert result["root_type"] == "hollow"
    assert _form(result, "past", "active", "هُوَ") == "قَالَ"
    assert _form(result, "past", "active", "أَنَا") == "قُلْتُ"
    assert _form(result, "past", "active", "هُنَّ") == "قُلْنَ"
    assert _form(result, "present", "active", "هُوَ") == "يَقُولُ"
    assert _form(result, "present", "active", "أَنْتِ") == "تَقُولِينَ"
    assert _form(result, "present", "active", "هُنَّ") == "يَقُلْنَ"
    assert _form(result, "imperative", "active", "أَنْتَ") == "قُلْ"
    assert _form(result, "imperative", "active", "أَنْتُمْ") == "قُولُوا"
    assert _form(result, "imperative", "active", "أَنْتُنَّ") == "قُلْنَ"


def test_defective_waw_form_i():
    result = conjugate_root("دعو", 1)
    assert result["root_type"] == "defective"
    assert _form(result, "past", "active", "هُوَ") == "دَعَا"
    assert _form(result, "past", "active", "هُمَا") == "دَعَوَا"
    assert _form(result, "past", "active", "أَنَا") == "دَعَوْتُ"
    assert _form(result, "present", "active", "هُوَ") == "يَدْعُو"
    assert _form(result, "present", "active", "أَنْتِ") == "تَدْعِينَ"
    assert _form(result, "imperative", "active", "أَنْتَ") == "اُدْعُ"
    assert _form(result, "imperative", "active", "أَنْتُمْ") == "اُدْعُوا"
    assert _form(result, "imperative", "active", "أَنْتُنَّ") == "اُدْعُونَ"


def test_defective_ya_form_i():
    result = conjugate_root("رمي", 1)
    assert result["root_type"] == "defective"
    assert _form(result, "past", "active", "هُوَ") == "رَمَى"
    assert _form(result, "past", "active", "هُمَا") == "رَمَيَا"
    assert _form(result, "past", "active", "أَنَا") == "رَمَيْتُ"
    assert _form(result, "present", "active", "هُوَ") == "يَرْمِي"
    assert _form(result, "present", "active", "هُنَّ") == "يَرْمِينَ"
    assert _form(result, "imperative", "active", "أَنْتَ") == "اِرْمِ"
    assert _form(result, "imperative", "active", "أَنْتُمْ") == "اِرْمُوا"
    assert _form(result, "imperative", "active", "أَنْتُنَّ") == "اِرْمِينَ"


def test_assimilated_form_i():
    result = conjugate_root("وعد", 1)
    assert result["root_type"] == "assimilated"
    assert _form(result, "past", "active", "هُوَ") == "وَعَدَ"
    assert _form(result, "present", "active", "هُوَ") == "يَعِدُ"
    assert _form(result, "present", "active", "أَنَا") == "أَعِدُ"
    assert _form(result, "imperative", "active", "أَنْتَ") == "عِدْ"


def test_doubled_form_i():
    result = conjugate_root("ردد", 1)
    assert result["root_type"] == "doubled"
    assert _form(result, "past", "active", "هُوَ") == "رَدَّ"
    assert _form(result, "past", "active", "أَنْتَ") == "رَدَدْتَ"
    assert _form(result, "past", "active", "هُنَّ") == "رَدَدْنَ"
    assert _form(result, "present", "active", "هُوَ") == "يَرُدُّ"
    assert _form(result, "present", "active", "هُنَّ") == "يَرْدُدْنَ"
    assert _form(result, "imperative", "active", "أَنْتَ") == "رُدَّ"
    assert _form(result, "imperative", "active", "أَنْتُنَّ") == "اُرْدُدْنَ"


def test_hamzated_form_i():
    result = conjugate_root("أخذ", 1)
    assert result["root_type"] == "hamzated"
    assert _form(result, "past", "active", "هُوَ") == "أَخَذَ"
    assert _form(result, "present", "active", "هُوَ") == "يَأْخُذُ"
    assert _form(result, "present", "active", "أَنَا") == "آخُذُ"
    assert _form(result, "imperative", "active", "أَنْتَ") == "خُذْ"


def test_weak_derived_form_is_explicitly_unsupported():
    result = conjugate_root("دعو", 2)
    assert result["supported"] is False
    assert "defective" in result["unsupported_reason"].lower()
    assert result["tables"] == []


def test_unknown_form_is_rejected():
    result = conjugate_root(SOUND, 99)
    assert result["supported"] is False
    assert "1..10" in result["unsupported_reason"]


@pytest.mark.asyncio
async def test_conjugate_endpoint_returns_full_table(client):
    response = await client.post("/api/v1/morphology/conjugate", json={"root": SOUND, "form": 1})
    assert response.status_code == 200
    data = response.json()
    assert data["supported"] is True
    assert data["verified"] is False
    assert data["disclaimer"] == DISCLAIMER
    assert len(data["tables"]) == 5
    assert len(data["tables"][0]["rows"]) == 13
    assert data["tables"][0]["rows"][0]["pronoun"] == "هُوَ"
