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


@pytest.mark.parametrize(
    ("root", "past", "present", "imperative"),
    [
        ("سمع", "سَمِعَ", "يَسْمَعُ", "اِسْمَعْ"),
        ("علم", "عَلِمَ", "يَعْلَمُ", "اِعْلَمْ"),
        ("شرب", "شَرِبَ", "يَشْرَبُ", "اِشْرَبْ"),
        ("دخل", "دَخَلَ", "يَدْخُلُ", "اُدْخُلْ"),
        ("خلق", "خَلَقَ", "يَخْلُقُ", "اُخْلُقْ"),
        ("كثر", "كَثُرَ", "يَكْثُرُ", "اُكْثُرْ"),
        ("ضرب", "ضَرَبَ", "يَضْرِبُ", "اِضْرِبْ"),
        ("ورث", "وَرِثَ", "يَرِثُ", "رِثْ"),
    ],
)
def test_form_i_uses_the_lexical_vowels_of_the_verb(root, past, present, imperative):
    result = conjugate_root(root, 1)
    assert _norm(result["past"]) == past
    assert _norm(result["present"]) == present
    assert _norm(result["imperative"]) == imperative


def test_form_i_past_vowel_carries_through_the_paradigm():
    result = conjugate_root("سمع", 1)
    assert _form(result, "past", "active", "أَنَا") == "سَمِعْتُ"
    assert _form(result, "past", "active", "هُمْ") == "سَمِعُوا"


def test_hollow_fatha_present_keeps_fatha_in_shortened_forms():
    result = conjugate_root("خوف", 1)
    assert _form(result, "past", "active", "أَنَا") == "خِفْتُ"
    assert _form(result, "present", "active", "هُنَّ") == "يَخَفْنَ"
    assert _form(result, "imperative", "active", "أَنْتُنَّ") == "خَفْنَ"


def test_doubled_expanded_forms_use_the_verb_vowels():
    result = conjugate_root("ظلل", 1)
    assert _form(result, "past", "active", "أَنَا") == "ظَلِلْتُ"
    assert _form(result, "present", "active", "هُنَّ") == "يَظْلَلْنَ"
    assert _form(result, "imperative", "active", "أَنْتُنَّ") == "اِظْلَلْنَ"
    assert _form(conjugate_root("ضلل", 1), "present", "active", "هُوَ") == "يَضِلُّ"


def test_defective_kasra_past_fatha_present():
    result = conjugate_root("خشي", 1)
    assert _form(result, "past", "active", "هُوَ") == "خَشِيَ"
    assert _form(result, "past", "active", "هُمْ") == "خَشُوا"
    assert _form(result, "past", "active", "أَنَا") == "خَشِيتُ"
    assert _form(result, "present", "active", "هُوَ") == "يَخْشَى"
    assert _form(result, "present", "active", "هُمْ") == "يَخْشَوْنَ"
    assert _form(result, "imperative", "active", "أَنْتَ") == "اِخْشَ"
    assert _form(result, "imperative", "active", "أَنْتُمْ") == "اِخْشَوْا"


def test_defective_fatha_past_fatha_present():
    result = conjugate_root("سعي", 1)
    assert _form(result, "past", "active", "هُوَ") == "سَعَى"
    assert _form(result, "past", "active", "أَنَا") == "سَعَيْتُ"
    assert _form(result, "present", "active", "هُوَ") == "يَسْعَى"
    assert _form(result, "present", "active", "أَنْتِ") == "تَسْعَيْنَ"


@pytest.mark.parametrize(("corpus_root", "root"), [("اخذ", "أخذ"), ("قرا", "قرأ"), ("سال", "سأل")])
def test_corpus_bare_alif_roots_are_treated_as_hamzated(corpus_root, root):
    result = conjugate_root(corpus_root, 1)
    assert result["root_type"] == "hamzated"
    assert result["tables"] == conjugate_root(root, 1)["tables"]


def test_hamza_seat_follows_neighbouring_vowels():
    read = conjugate_root("قرأ", 1)
    assert _form(read, "past", "active", "هُوَ") == "قَرَأَ"
    assert _table(read, "past", "active")["rows"][1]["form"] == "قَرَآ"
    assert _form(read, "past", "passive", "هُوَ") == "قُرِئَ"
    assert _form(read, "present", "active", "أَنْتِ") == "تَقْرَئِينَ"
    ask = conjugate_root("سأل", 1)
    assert _form(ask, "past", "passive", "هُوَ") == "سُئِلَ"
    assert _form(ask, "present", "active", "هُوَ") == "يَسْأَلُ"
    permit = conjugate_root("أذن", 1)
    assert _form(permit, "past", "active", "هُوَ") == "أَذِنَ"
    assert _form(permit, "imperative", "active", "أَنْتَ") == "اِئْذَنْ"


@pytest.mark.parametrize("root", ["زخش", "وذر"])
def test_form_i_with_unknown_vowels_is_unsupported_not_guessed(root):
    result = conjugate_root(root, 1)
    assert result["supported"] is False
    assert "vowel" in result["unsupported_reason"]
    assert result["tables"] == []


def test_doubled_hamzated_root_is_unsupported():
    result = conjugate_root("أمم", 1)
    assert result["root_type"] == "mixed"
    assert result["supported"] is False


def test_hamzated_passive_present_keeps_the_prefix_damma():
    result = conjugate_root("أخذ", 1)
    assert _form(result, "present", "passive", "هُوَ") == "يُؤْخَذُ"
    assert _form(result, "present", "passive", "أَنَا") == "أُوخَذُ"


@pytest.mark.parametrize(
    ("root", "past", "present", "imperative"),
    [
        ("صبر", "اصْطَبَرَ", "يَصْطَبِرُ", "اصْطَبِرْ"),
        ("ضرب", "اضْطَرَبَ", "يَضْطَرِبُ", "اضْطَرِبْ"),
        ("طلع", "اطَّلَعَ", "يَطَّلِعُ", "اطَّلِعْ"),
        ("ظلم", "اظَّلَمَ", "يَظَّلِمُ", "اظَّلِمْ"),
        ("ذكر", "ادَّكَرَ", "يَدَّكِرُ", "ادَّكِرْ"),
        ("زجر", "ازْدَجَرَ", "يَزْدَجِرُ", "ازْدَجِرْ"),
        ("تبع", "اتَّبَعَ", "يَتَّبِعُ", "اتَّبِعْ"),
        ("كسب", "اكْتَسَبَ", "يَكْتَسِبُ", "اكْتَسِبْ"),
    ],
)
def test_form_viii_assimilates_the_infixed_ta(root, past, present, imperative):
    result = conjugate_root(root, 8)
    assert _norm(result["past"]) == _norm(past)
    assert _norm(result["present"]) == _norm(present)
    assert _norm(result["imperative"]) == _norm(imperative)


def test_form_viii_passive_is_assimilated_too():
    result = conjugate_root("زجر", 8)
    assert _form(result, "past", "passive", "هُوَ") == _norm("اُزْدُجِرَ")


def test_identical_letters_merge_at_the_suffix():
    be = conjugate_root("كون", 1)
    assert _form(be, "past", "active", "نَحْنُ") == _norm("كُنَّا")
    assert _form(be, "past", "active", "هُنَّ") == _norm("كُنَّ")
    assert _form(be, "present", "active", "هُنَّ") == _norm("يَكُنَّ")
    assert _form(conjugate_root("موت", 1), "past", "active", "أَنَا") == _norm("مُتُّ")


def test_hollow_verb_ending_in_hamza():
    come = conjugate_root("جيا", 1)
    assert come["root_type"] == "hollow"
    assert _form(come, "past", "active", "هُوَ") == "جَاءَ"
    assert _form(come, "past", "active", "هِيَ") == "جَاءَتْ"
    assert _form(come, "past", "active", "أَنَا") == "جِئْتُ"
    assert _form(come, "past", "passive", "هُوَ") == "جِيءَ"
    assert _form(come, "present", "active", "هُوَ") == "يَجِيءُ"
    assert _form(come, "present", "active", "هُمْ") == "يَجِيئُونَ"
    assert _form(come, "imperative", "active", "أَنْتَ") == "جِئْ"
    will = conjugate_root("شيا", 1)
    assert _form(will, "past", "active", "هُوَ") == "شَاءَ"
    assert _form(will, "present", "active", "هُوَ") == "يَشَاءُ"
    assert _form(will, "present", "active", "هُنَّ") == "يَشَأْنَ"


def test_defective_verb_starting_with_hamza():
    result = conjugate_root("اتي", 1)
    assert result["root_type"] == "defective"
    assert _form(result, "past", "active", "هُوَ") == "أَتَى"
    assert _form(result, "present", "active", "هُوَ") == "يَأْتِي"
    assert _form(result, "present", "active", "أَنَا") == "آتِي"
    assert _form(result, "present", "passive", "هُوَ") == "يُؤْتَى"
    assert _form(result, "imperative", "active", "أَنْتَ") == "اِئْتِ"


def test_to_see_drops_its_hamza_in_the_present():
    result = conjugate_root("راي", 1)
    assert _form(result, "past", "active", "هُوَ") == "رَأَى"
    assert _form(result, "past", "active", "أَنَا") == "رَأَيْتُ"
    assert _form(result, "past", "passive", "هُوَ") == "رُئِيَ"
    assert _form(result, "present", "active", "هُوَ") == "يَرَى"
    assert _form(result, "present", "active", "هُمْ") == "يَرَوْنَ"
    assert _form(result, "present", "passive", "هُوَ") == "يُرَى"
    assert _form(result, "imperative", "active", "أَنْتُمْ") == "رَوْا"
