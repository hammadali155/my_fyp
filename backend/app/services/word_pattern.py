"""Name the pattern (wazn) of a corpus word from its tags, or return None.

A pattern is only stated when the verb form or participle tag fixes it, or when
the root has three strong letters that can be matched one by one.
"""

from __future__ import annotations

from typing import Any

from app.db.form_i_vowels import FORM_I_VOWELS
from app.services.morphology_service import VERB_FORMS_CATALOG, derive_pattern

WEAK = frozenset("اأإآؤئءوي")
FORM_I_PAST = {"a": "فَعَلَ", "i": "فَعِلَ", "u": "فَعُلَ"}
ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII")
ACTIVE = (
    "فَاعِل", "مُفَعِّل", "مُفَاعِل", "مُفْعِل", "مُتَفَعِّل", "مُتَفَاعِل", "مُنْفَعِل", "مُفْتَعِل", "مُفْعَلّ", "مُسْتَفْعِل",
)
PASSIVE = (
    "مَفْعُول", "مُفَعَّل", "مُفَاعَل", "مُفْعَل", "مُتَفَعَّل", "مُتَفَاعَل", "مُنْفَعَل", "مُفْتَعَل", None, "مُسْتَفْعَل",
)
VERBAL_NOUN = (
    None, "تَفْعِيل", None, "إِفْعَال", "تَفَعُّل", "تَفَاعُل", "انْفِعَال", "افْتِعَال", "افْعِلَال", "اسْتِفْعَال",
)


def form_number(pattern: str | None, pos: str | None, derived: str | None) -> int | None:
    """Read the stored "(IV)"; verbs and participles without one are Form I."""
    name = (pattern or "").strip("()")
    if name in ROMAN:
        return ROMAN.index(name) + 1
    return 1 if pos == "V" or derived in ("ACT_PCPL", "PASS_PCPL") else None


def derived_tag(features: dict[str, Any] | None) -> str | None:
    """Return the participle or verbal noun tag of a stored word."""
    for segment in (features or {}).get("segments", []):
        tags = str(segment.get("features", "")).split("|")
        if "PCPL" in tags:
            return "PASS_PCPL" if "PASS" in tags else "ACT_PCPL"
        if "VN" in tags:
            return "VN"
    return None


def verb_form_info(form: int | None) -> dict[str, Any] | None:
    info = next((item for item in VERB_FORMS_CATALOG if item["form"] == form), None)
    if info is None:
        return None
    return {
        "form_number": info["form"],
        "name": info["name"],
        "pattern_past": info["pattern_past"],
        "pattern_present": info["pattern_present"],
        "verbal_noun": info["verbal_noun"],
        "description": info["description"],
    }


def word_pattern(
    pos: str | None, form: int | None, derived: str | None, lemma: str | None, root: str | None
) -> str | None:
    letters = (root or "").replace(" ", "")
    if form is not None and form <= 10:
        if pos == "V":
            if form > 1:
                return str(VERB_FORMS_CATALOG[form - 1]["pattern_past"])
            vowels = FORM_I_VOWELS.get(letters.replace("ا", "أ"))
            if vowels is not None:
                return FORM_I_PAST.get(vowels[0])
        table = {"ACT_PCPL": ACTIVE, "PASS_PCPL": PASSIVE, "VN": VERBAL_NOUN}.get(derived or "")
        if table is not None and table[form - 1] is not None:
            return table[form - 1]
    strong = len(letters) == 3 and not WEAK & set(letters) and letters[1] != letters[2]
    return derive_pattern(lemma, root) if strong else None
