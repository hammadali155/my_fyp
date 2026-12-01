"""Rule-based Classical Arabic verb conjugation (Sarf).

Generates a full pronoun paradigm for Forms I-X. Sound roots are generated for
every form; weak roots are generated where the classical rules are
unambiguous, and unsupported combinations are reported explicitly instead of
emitting a guessed form. Nothing here is corpus-verified: callers must show
``DISCLAIMER`` with the table.
"""

from __future__ import annotations

from typing import Any

from app.services.morphology_service import (
    HAMZA_LETTERS,
    IMPERATIVE_PATTERNS,
    VERB_FORMS_CATALOG,
    fill_pattern,
    strip_tashkeel,
)

FATHA = "\u064e"
DAMMA = "\u064f"
KASRA = "\u0650"
SUKUN = "\u0652"
SHADDA = "\u0651"

DISCLAIMER = "Generated grammar table — not corpus-verified."


def _v(letter: str, haraka: str) -> str:
    return letter + haraka


PAST_PRONOUNS: list[tuple[str, str]] = [
    ("هُوَ", "he"),
    ("هُمَا", "they two (m)"),
    ("هُمْ", "they (m)"),
    ("هِيَ", "she"),
    ("هُمَا", "they two (f)"),
    ("هُنَّ", "they (f)"),
    ("أَنْتَ", "you (m sg)"),
    ("أَنْتُمَا", "you two"),
    ("أَنْتُمْ", "you (m pl)"),
    ("أَنْتِ", "you (f sg)"),
    ("أَنْتُنَّ", "you (f pl)"),
    ("أَنَا", "I"),
    ("نَحْنُ", "we"),
]

IMPERATIVE_PRONOUNS: list[tuple[str, str]] = [
    ("أَنْتَ", "you (m sg)"),
    ("أَنْتُمَا", "you two"),
    ("أَنْتُمْ", "you (m pl)"),
    ("أَنْتِ", "you (f sg)"),
    ("أَنْتُنَّ", "you (f pl)"),
]

PAST_SUFFIXES: list[str | None] = [
    None,
    "َا",
    "ُوا",
    "َتْ",
    "َتَا",
    "ْنَ",
    "ْتَ",
    "ْتُمَا",
    "ْتُمْ",
    "ْتِ",
    "ْتُنَّ",
    "ْتُ",
    "ْنَا",
]

PASSIVE_PAST_PATTERNS: dict[int, str] = {
    1: "فُعِلَ",
    2: "فُعِّلَ",
    3: "فُوعِلَ",
    4: "أُفْعِلَ",
    5: "تُفُعِّلَ",
    6: "تُفُوعِلَ",
    7: "اُنْفُعِلَ",
    8: "اُفْتُعِلَ",
    9: "اُفْعُلَّ",
    10: "اُسْتُفْعِلَ",
}

PASSIVE_PRESENT_PATTERNS: dict[int, str] = {
    1: "يُفْعَلُ",
    2: "يُفَعَّلُ",
    3: "يُفَاعَلُ",
    4: "يُفْعَلُ",
    5: "يُتَفَعَّلُ",
    6: "يُتَفَاعَلُ",
    7: "يُنْفَعَلُ",
    8: "يُفْتَعَلُ",
    9: "يُفْعَلُّ",
    10: "يُسْتَفْعَلُ",
}

FORM_I_PRESENT_VOWEL: dict[str, str] = {
    "كتب": DAMMA,
    "نصر": DAMMA,
    "كفر": DAMMA,
    "ضرب": KASRA,
    "جلس": KASRA,
    "شرب": FATHA,
    "فتح": FATHA,
    "ذهب": FATHA,
    "سمع": FATHA,
    "علم": FATHA,
    "عمل": FATHA,
    "رحم": FATHA,
    "حفظ": FATHA,
    "قرأ": FATHA,
    "أخذ": DAMMA,
}

HOLLOW_PRESENT_VOWEL: dict[str, str] = {
    "قول": DAMMA,
    "بيع": KASRA,
    "خوف": FATHA,
    "نوم": FATHA,
    "صوم": DAMMA,
    "عود": DAMMA,
    "سير": KASRA,
    "هيب": FATHA,
}

ASSIMILATED_PRESENT_VOWEL: dict[str, str] = {
    "وعد": KASRA,
    "وجد": KASRA,
    "وصل": KASRA,
    "وضع": FATHA,
    "وثق": KASRA,
}

DOUBLED_PRESENT_VOWEL: dict[str, str] = {
    "ردد": DAMMA,
    "مدد": DAMMA,
    "شدد": DAMMA,
    "حلل": DAMMA,
    "ظلل": FATHA,
    "ملل": FATHA,
}

ROOT_ALIASES: dict[str, str] = {
    "قال": "قول",
    "باع": "بيع",
    "خاف": "خوف",
    "نام": "نوم",
    "صام": "صوم",
    "عاد": "عود",
    "سار": "سير",
    "هاب": "هيب",
    "دعا": "دعو",
    "رمى": "رمي",
}

_DERIVED_SUPPORT: dict[str, set[int]] = {
    "sound": set(range(1, 11)),
    "assimilated": {1, 2, 3, 4, 5, 6, 10},
    "hollow": {1, 2, 3, 5, 6},
    "defective": {1},
    "doubled": {1, 2, 3, 5, 6},
    "hamzated": {1},
    "mixed": set(),
}


def _drop_final_haraka(text: str) -> str:
    if text and text[-1] in {FATHA, DAMMA, KASRA, SUKUN}:
        return text[:-1]
    return text


def _root_letters(root: str) -> str:
    clean = strip_tashkeel(root).replace(".", "").strip()
    clean = ROOT_ALIASES.get(clean, clean)
    if len(clean) == 3 and clean[2] in {"ا", "ى"}:
        clean = clean[:2] + ("و" if clean[2] == "ا" else "ي")
    return clean


def classify_root_type(root: str) -> str:
    letters = _root_letters(root)
    if len(letters) != 3:
        return "unsupported"
    weak_positions = [index for index, letter in enumerate(letters) if letter in "وي"]
    if letters[1] == letters[2]:
        return "doubled"
    if len(weak_positions) > 1:
        return "mixed"
    if len(weak_positions) == 1:
        return ("assimilated", "hollow", "defective")[weak_positions[0]]
    if any(letter in HAMZA_LETTERS for letter in letters):
        return "hamzated"
    return "sound"


def _rows(pronouns: list[tuple[str, str]], forms: list[str]) -> list[dict[str, str]]:
    return [
        {"pronoun": pronoun, "pronoun_en": english, "form": form}
        for (pronoun, english), form in zip(pronouns, forms, strict=True)
    ]


def _past_regular(base: str) -> list[str]:
    stem = _drop_final_haraka(base)
    return [base if suffix is None else stem + suffix for suffix in PAST_SUFFIXES]


def _present_regular(base: str) -> list[str]:
    prefix_vowel = base[1]
    stem = base[2:]
    bare = _drop_final_haraka(stem)
    persons = ["ي", "ي", "ي", "ت", "ت", "ي", "ت", "ت", "ت", "ت", "ت", "أ", "ن"]
    forms: list[str] = []
    for index, person in enumerate(persons):
        prefix = person + prefix_vowel
        if index in (0, 3, 6, 11, 12):
            form = prefix + stem
        elif index in (1, 4, 7):
            form = prefix + bare + "َانِ"
        elif index in (2, 8):
            form = prefix + stem + "ونَ"
        elif index in (5, 10):
            form = prefix + bare + "ْنَ"
        else:
            form = prefix + stem[:-1] + KASRA + "ينَ"
        forms.append(form)
    forms[11] = _join_hamza(forms[11])
    return forms


def _join_hamza(form: str) -> str:
    if form.startswith("أَأْ") and len(form) > 4:
        return "آ" + form[4:]
    return form


def _imperative_regular(base: str) -> list[str]:
    stem = _drop_final_haraka(base)
    return [base, stem + "َا", stem + "ُوا", stem + "ِي", stem + "ْنَ"]


def _imperative_from_stem(stem: str) -> list[str]:
    return [stem + SUKUN, stem + "َا", stem + "ُوا", stem + "ِي", stem + "ْنَ"]


def _fix_long_vowels(text: str) -> str:
    return text.replace("ُوْ", "ُو").replace("ِيْ", "ِي")


def _fix_hamza_seats(text: str) -> str:
    for prefix in ("يُ", "تُ", "نُ", "أُ"):
        text = text.replace(prefix + "أْ", prefix[:-1] + "ؤْ")
    return text


def _clean(form: str) -> str:
    return _fix_hamza_seats(_fix_long_vowels(form))


def _sound_bases(root: str, form: int) -> tuple[str, str, str, str, str]:
    form_info = next(item for item in VERB_FORMS_CATALOG if item["form"] == form)
    past = fill_pattern(form_info["pattern_past"], root)
    present = fill_pattern(form_info["pattern_present"], root)
    imperative = fill_pattern(IMPERATIVE_PATTERNS[form], root)
    past_passive = fill_pattern(PASSIVE_PAST_PATTERNS[form], root)
    present_passive = fill_pattern(PASSIVE_PRESENT_PATTERNS[form], root)
    return past, present, imperative, past_passive, present_passive


def _form_i_sound_bases(letters: str) -> tuple[str, str, str, str, str]:
    r1, r2, r3 = letters[0], letters[1], letters[2]
    vowel = FORM_I_PRESENT_VOWEL.get(letters, FATHA)
    past = _v(r1, FATHA) + _v(r2, FATHA) + _v(r3, FATHA)
    present = "يَ" + _v(r1, SUKUN) + _v(r2, vowel) + _v(r3, DAMMA)
    helping = DAMMA if vowel == DAMMA else KASRA
    imperative = _v("ا", helping) + _v(r1, SUKUN) + _v(r2, vowel) + _v(r3, SUKUN)
    past_passive = _v(r1, DAMMA) + _v(r2, KASRA) + _v(r3, FATHA)
    present_passive = "يُ" + _v(r1, SUKUN) + _v(r2, FATHA) + _v(r3, DAMMA)
    return past, present, imperative, past_passive, present_passive


def _form_i_assimilated_bases(letters: str) -> tuple[str, str, str, str, str]:
    r1, r2, r3 = letters[0], letters[1], letters[2]
    past = _v(r1, FATHA) + _v(r2, FATHA) + _v(r3, FATHA)
    if r1 == "و":
        vowel = ASSIMILATED_PRESENT_VOWEL.get(letters, KASRA)
        present = "يَ" + _v(r2, vowel) + _v(r3, DAMMA)
        core = _v(r2, vowel) + r3
        imperative = _imperative_from_stem(core)[0]
    else:
        vowel = FORM_I_PRESENT_VOWEL.get(letters, FATHA)
        present = "يَ" + _v(r1, SUKUN) + _v(r2, vowel) + _v(r3, DAMMA)
        imperative = _v("ا", KASRA) + _v(r1, SUKUN) + _v(r2, vowel) + _v(r3, SUKUN)
    past_passive = _v(r1, DAMMA) + _v(r2, KASRA) + _v(r3, FATHA)
    present_passive = "يُ" + _v(r1, SUKUN) + _v(r2, FATHA) + _v(r3, DAMMA)
    return past, present, imperative, past_passive, present_passive


def _form_i_hollow_bases(letters: str) -> tuple[str, str, str, str, str]:
    r1, r3 = letters[0], letters[2]
    vowel = HOLLOW_PRESENT_VOWEL.get(letters, FATHA)
    past = _v(r1, FATHA) + "ا" + _v(r3, FATHA)
    weak = "و" if vowel == DAMMA else ("ي" if vowel == KASRA else "ا")
    present = "يَ" + _v(r1, vowel) + weak + _v(r3, DAMMA)
    past_passive = _v(r1, KASRA) + "ي" + _v(r3, FATHA)
    present_passive = "يُ" + _v(r1, FATHA) + "ا" + _v(r3, DAMMA)
    imperative_stem = _v(r1, vowel) + r3
    imperative = imperative_stem + SUKUN
    return past, present, imperative, past_passive, present_passive


def _form_i_defective_bases(letters: str) -> tuple[str, str, str, str, str]:
    r1, r2, connector = letters[0], letters[1], letters[2]
    stem = _v(r1, FATHA) + _v(r2, FATHA)
    past = stem + ("ا" if connector == "و" else "ى")
    middle = DAMMA if connector == "و" else KASRA
    core = _v(r1, SUKUN) + _v(r2, middle)
    present = "يَ" + core + connector
    past_passive = _v(r1, DAMMA) + _v(r2, KASRA) + "ي" + FATHA
    present_passive = "يُ" + _v(r1, SUKUN) + _v(r2, FATHA) + "ى"
    helping = DAMMA if connector == "و" else KASRA
    imperative = _v("ا", helping) + core
    return past, present, imperative, past_passive, present_passive


def _form_i_doubled_bases(letters: str) -> tuple[str, str, str, str, str]:
    r1, r2 = letters[0], letters[1]
    vowel = DOUBLED_PRESENT_VOWEL.get(letters, DAMMA)
    past = _v(r1, FATHA) + r2 + SHADDA + FATHA
    present = "يَ" + _v(r1, vowel) + r2 + SHADDA + DAMMA
    imperative = _v(r1, vowel) + r2 + SHADDA + FATHA
    past_passive = _v(r1, DAMMA) + r2 + SHADDA + FATHA
    present_passive = "يُ" + _v(r1, FATHA) + r2 + SHADDA + DAMMA
    return past, present, imperative, past_passive, present_passive


def _form_i_hamzated_bases(letters: str) -> tuple[str, str, str, str, str]:
    r1, r2, r3 = letters[0], letters[1], letters[2]
    vowel = FORM_I_PRESENT_VOWEL.get(letters, FATHA)
    past = _v(r1, FATHA) + _v(r2, FATHA) + _v(r3, FATHA)
    present = "يَ" + _v(r1, SUKUN) + _v(r2, vowel) + _v(r3, DAMMA)
    irregular = {"أخذ": "خُذْ", "أكل": "كُلْ", "أمر": "مُرْ"}
    imperative = irregular.get(letters, _v("ا", KASRA) + _v(r1, SUKUN) + _v(r2, vowel) + _v(r3, SUKUN))
    past_passive = _v(r1, DAMMA) + _v(r2, KASRA) + _v(r3, FATHA)
    present_passive = "يُ" + _v(r1, SUKUN) + _v(r2, FATHA) + _v(r3, DAMMA)
    return past, present, imperative, past_passive, present_passive


def _form_i_rows(
    root_type: str, letters: str
) -> tuple[str, str, str, str, str, list[str], list[str], list[str], list[str], list[str]]:
    if root_type == "sound":
        past, present, imperative, past_passive, present_passive = _form_i_sound_bases(letters)
    elif root_type == "assimilated":
        past, present, imperative, past_passive, present_passive = _form_i_assimilated_bases(letters)
    elif root_type == "hollow":
        past, present, imperative, past_passive, present_passive = _form_i_hollow_bases(letters)
    elif root_type == "defective":
        past, present, imperative, past_passive, present_passive = _form_i_defective_bases(letters)
    elif root_type == "doubled":
        past, present, imperative, past_passive, present_passive = _form_i_doubled_bases(letters)
    else:
        past, present, imperative, past_passive, present_passive = _form_i_hamzated_bases(letters)

    if root_type == "hollow":
        return _hollow_rows(letters, past, present, imperative, past_passive, present_passive)
    if root_type == "defective":
        return _defective_rows(letters, past, present, imperative, past_passive, present_passive)
    if root_type == "doubled":
        return _doubled_rows(letters, past, present, imperative, past_passive, present_passive)
    if root_type == "assimilated" and letters[0] == "و":
        return _assimilated_rows(letters, past, present, imperative, past_passive, present_passive)

    return (
        past,
        present,
        imperative,
        past_passive,
        present_passive,
        _past_regular(past),
        _present_regular(present),
        _imperative_regular(imperative),
        _past_regular(past_passive),
        _present_regular(present_passive),
    )


def _assimilated_rows(
    letters: str, past: str, present: str, imperative: str, past_passive: str, present_passive: str
) -> tuple[str, str, str, str, str, list[str], list[str], list[str], list[str], list[str]]:
    present_forms = _present_regular(present)
    core = present[2:-1]
    imperative_forms = _imperative_from_stem(core)
    return (
        past,
        present,
        imperative,
        past_passive,
        present_passive,
        _past_regular(past),
        present_forms,
        imperative_forms,
        _past_regular(past_passive),
        _present_regular(present_passive),
    )


def _hollow_rows(
    letters: str, past: str, present: str, imperative: str, past_passive: str, present_passive: str
) -> tuple[str, str, str, str, str, list[str], list[str], list[str], list[str], list[str]]:
    r1, r3 = letters[0], letters[2]
    vowel = HOLLOW_PRESENT_VOWEL.get(letters, FATHA)
    reduced_vowel = DAMMA if vowel == DAMMA else KASRA
    reduced_stem = _v(r1, reduced_vowel) + r3
    past_stem = _drop_final_haraka(past)
    past_forms = [
        past,
        past_stem + "َا",
        past_stem + "ُوا",
        past_stem + "َتْ",
        past_stem + "َتَا",
        reduced_stem + "ْنَ",
        reduced_stem + "ْتَ",
        reduced_stem + "ْتُمَا",
        reduced_stem + "ْتُمْ",
        reduced_stem + "ْتِ",
        reduced_stem + "ْتُنَّ",
        reduced_stem + "ْتُ",
        reduced_stem + "ْنَا",
    ]
    present_forms = _present_regular(present)
    present_core = present[2:-1]
    present_forms[5] = "يَ" + reduced_stem + "ْنَ"
    present_forms[10] = "تَ" + reduced_stem + "ْنَ"
    imperative_stem = _v(r1, vowel) + r3
    imperative_forms = [
        imperative_stem + SUKUN,
        present_core + "َا",
        present_core + "ُوا",
        present_core + "ِي",
        reduced_stem + "ْنَ",
    ]
    passive_stem = _v(r1, KASRA) + r3
    past_passive_forms = [
        past_passive,
        _drop_final_haraka(past_passive) + "َا",
        _drop_final_haraka(past_passive) + "ُوا",
        _drop_final_haraka(past_passive) + "َتْ",
        _drop_final_haraka(past_passive) + "َتَا",
        passive_stem + "ْنَ",
        passive_stem + "ْتَ",
        passive_stem + "ْتُمَا",
        passive_stem + "ْتُمْ",
        passive_stem + "ْتِ",
        passive_stem + "ْتُنَّ",
        passive_stem + "ْتُ",
        passive_stem + "ْنَا",
    ]
    present_passive_forms = _present_regular(present_passive)
    passive_core = _v(r1, FATHA) + r3
    present_passive_forms[5] = "يُ" + passive_core + "ْنَ"
    present_passive_forms[10] = "تُ" + passive_core + "ْنَ"
    return (
        past,
        present,
        imperative,
        past_passive,
        present_passive,
        past_forms,
        present_forms,
        imperative_forms,
        past_passive_forms,
        present_passive_forms,
    )


def _defective_rows(
    letters: str, past: str, present: str, imperative: str, past_passive: str, present_passive: str
) -> tuple[str, str, str, str, str, list[str], list[str], list[str], list[str], list[str]]:
    r1, r2, connector = letters[0], letters[1], letters[2]
    stem = _v(r1, FATHA) + _v(r2, FATHA)
    past_forms = [
        past,
        stem + connector + "َا",
        stem + "وْا",
        stem + "تْ",
        stem + "تَا",
        stem + connector + "ْنَ",
        stem + connector + "ْتَ",
        stem + connector + "ْتُمَا",
        stem + connector + "ْتُمْ",
        stem + connector + "ْتِ",
        stem + connector + "ْتُنَّ",
        stem + connector + "ْتُ",
        stem + connector + "ْنَا",
    ]
    middle = DAMMA if connector == "و" else KASRA
    core = _v(r1, SUKUN) + _v(r2, middle)
    damma_core = _v(r1, SUKUN) + _v(r2, DAMMA)
    kasra_core = _v(r1, SUKUN) + _v(r2, KASRA)
    plural_weak = ("ونَ") if connector == "و" else ("ينَ")
    present_forms = [
        "يَ" + core + connector,
        "يَ" + core + connector + "َانِ",
        "يَ" + damma_core + "ونَ",
        "تَ" + core + connector,
        "تَ" + core + connector + "َانِ",
        "يَ" + core + plural_weak,
        "تَ" + core + connector,
        "تَ" + core + connector + "َانِ",
        "تَ" + damma_core + "ونَ",
        "تَ" + kasra_core + "ينَ",
        "تَ" + core + plural_weak,
        "أَ" + core + connector,
        "نَ" + core + connector,
    ]
    helping = DAMMA if connector == "و" else KASRA
    imperative_forms = [
        _v("ا", helping) + core,
        _v("ا", helping) + core + connector + "َا",
        _v("ا", helping) + damma_core + "وا",
        _v("ا", helping) + kasra_core + "ي",
        _v("ا", helping) + core + plural_weak,
    ]
    passive_stem = _v(r1, DAMMA) + _v(r2, KASRA)
    past_passive_forms = [
        past_passive,
        passive_stem + "يَا",
        _v(r1, DAMMA) + _v(r2, DAMMA) + "وا",
        passive_stem + "يَتْ",
        passive_stem + "يَتَا",
        passive_stem + "ينَ",
        passive_stem + "يتَ",
        passive_stem + "يتُمَا",
        passive_stem + "يتُمْ",
        passive_stem + "يتِ",
        passive_stem + "يتُنَّ",
        passive_stem + "يتُ",
        passive_stem + "ينَا",
    ]
    passive_core = _v(r1, SUKUN) + _v(r2, FATHA)
    present_passive_forms = [
        "يُ" + passive_core + "ى",
        "يُ" + passive_core + "يَانِ",
        "يُ" + passive_core + "وْنَ",
        "تُ" + passive_core + "ى",
        "تُ" + passive_core + "يَانِ",
        "يُ" + passive_core + "يْنَ",
        "تُ" + passive_core + "ى",
        "تُ" + passive_core + "يَانِ",
        "تُ" + passive_core + "وْنَ",
        "تُ" + passive_core + "يْنَ",
        "تُ" + passive_core + "يْنَ",
        "أُ" + passive_core + "ى",
        "نُ" + passive_core + "ى",
    ]
    return (
        past,
        present,
        imperative,
        past_passive,
        present_passive,
        past_forms,
        present_forms,
        imperative_forms,
        past_passive_forms,
        present_passive_forms,
    )


def _doubled_rows(
    letters: str, past: str, present: str, imperative: str, past_passive: str, present_passive: str
) -> tuple[str, str, str, str, str, list[str], list[str], list[str], list[str], list[str]]:
    r1, r2 = letters[0], letters[1]
    vowel = DOUBLED_PRESENT_VOWEL.get(letters, DAMMA)
    past_forms = [
        past,
        _drop_final_haraka(past) + "َا",
        _v(r1, FATHA) + r2 + SHADDA + DAMMA + "وا",
        _drop_final_haraka(past) + "َتْ",
        _drop_final_haraka(past) + "َتَا",
        _v(r1, FATHA) + _v(r2, FATHA) + r2 + "ْنَ",
        _v(r1, FATHA) + _v(r2, FATHA) + r2 + "ْتَ",
        _v(r1, FATHA) + _v(r2, FATHA) + r2 + "ْتُمَا",
        _v(r1, FATHA) + _v(r2, FATHA) + r2 + "ْتُمْ",
        _v(r1, FATHA) + _v(r2, FATHA) + r2 + "ْتِ",
        _v(r1, FATHA) + _v(r2, FATHA) + r2 + "ْتُنَّ",
        _v(r1, FATHA) + _v(r2, FATHA) + r2 + "ْتُ",
        _v(r1, FATHA) + _v(r2, FATHA) + r2 + "ْنَا",
    ]
    present_forms = [
        present,
        "يَ" + _v(r1, vowel) + r2 + SHADDA + "َانِ",
        "يَ" + _v(r1, vowel) + r2 + SHADDA + DAMMA + "ونَ",
        "تَ" + _v(r1, vowel) + r2 + SHADDA + DAMMA,
        "تَ" + _v(r1, vowel) + r2 + SHADDA + "َانِ",
        "يَ" + _v(r1, SUKUN) + _v(r2, DAMMA) + _v(r2, SUKUN) + "نَ",
        "تَ" + _v(r1, vowel) + r2 + SHADDA + DAMMA,
        "تَ" + _v(r1, vowel) + r2 + SHADDA + "َانِ",
        "تَ" + _v(r1, vowel) + r2 + SHADDA + DAMMA + "ونَ",
        "تَ" + _v(r1, vowel) + r2 + SHADDA + KASRA + "ينَ",
        "تَ" + _v(r1, SUKUN) + _v(r2, DAMMA) + _v(r2, SUKUN) + "نَ",
        "أَ" + _v(r1, vowel) + r2 + SHADDA + DAMMA,
        "نَ" + _v(r1, vowel) + r2 + SHADDA + DAMMA,
    ]
    imperative_forms = [
        imperative,
        _v(r1, vowel) + r2 + SHADDA + "َا",
        _v(r1, vowel) + r2 + SHADDA + DAMMA + "وا",
        _v(r1, vowel) + r2 + SHADDA + KASRA + "ي",
        _v("ا", DAMMA if vowel == DAMMA else KASRA)
        + _v(r1, SUKUN)
        + _v(r2, DAMMA)
        + _v(r2, SUKUN)
        + "نَ",
    ]
    passive_past_forms = [
        past_passive,
        _drop_final_haraka(past_passive) + "َا",
        _v(r1, DAMMA) + r2 + SHADDA + DAMMA + "وا",
        _drop_final_haraka(past_passive) + "َتْ",
        _drop_final_haraka(past_passive) + "َتَا",
        _v(r1, DAMMA) + _v(r2, KASRA) + r2 + "ْنَ",
        _v(r1, DAMMA) + _v(r2, KASRA) + r2 + "ْتَ",
        _v(r1, DAMMA) + _v(r2, KASRA) + r2 + "ْتُمَا",
        _v(r1, DAMMA) + _v(r2, KASRA) + r2 + "ْتُمْ",
        _v(r1, DAMMA) + _v(r2, KASRA) + r2 + "ْتِ",
        _v(r1, DAMMA) + _v(r2, KASRA) + r2 + "ْتُنَّ",
        _v(r1, DAMMA) + _v(r2, KASRA) + r2 + "ْتُ",
        _v(r1, DAMMA) + _v(r2, KASRA) + r2 + "ْنَا",
    ]
    present_passive_forms = [
        present_passive,
        "يُ" + _v(r1, FATHA) + r2 + SHADDA + "َانِ",
        "يُ" + _v(r1, FATHA) + r2 + SHADDA + DAMMA + "ونَ",
        "تُ" + _v(r1, FATHA) + r2 + SHADDA + DAMMA,
        "تُ" + _v(r1, FATHA) + r2 + SHADDA + "َانِ",
        "يُ" + _v(r1, SUKUN) + _v(r2, FATHA) + _v(r2, SUKUN) + "نَ",
        "تُ" + _v(r1, FATHA) + r2 + SHADDA + DAMMA,
        "تُ" + _v(r1, FATHA) + r2 + SHADDA + "َانِ",
        "تُ" + _v(r1, FATHA) + r2 + SHADDA + DAMMA + "ونَ",
        "تُ" + _v(r1, FATHA) + r2 + SHADDA + KASRA + "ينَ",
        "تُ" + _v(r1, SUKUN) + _v(r2, FATHA) + _v(r2, SUKUN) + "نَ",
        "أُ" + _v(r1, FATHA) + r2 + SHADDA + DAMMA,
        "نُ" + _v(r1, FATHA) + r2 + SHADDA + DAMMA,
    ]
    return (
        past,
        present,
        imperative,
        past_passive,
        present_passive,
        past_forms,
        present_forms,
        imperative_forms,
        passive_past_forms,
        present_passive_forms,
    )


def _table(tense: str, voice: str, rows: list[dict[str, str]]) -> dict[str, Any]:
    label = f"{tense.capitalize()} — {voice}"
    return {"tense": tense, "voice": voice, "label": label, "rows": rows}


def _unsupported(root: str, form: int, root_type: str, reason: str) -> dict[str, Any]:
    return {
        "root": root,
        "form": form,
        "supported": False,
        "unsupported_reason": reason,
        "root_type": root_type,
        "verified": False,
        "disclaimer": DISCLAIMER,
        "past": None,
        "present": None,
        "imperative": None,
        "verbal_noun_pattern": None,
        "form_name": None,
        "tables": [],
        "notes": [],
    }


def conjugate_root(root: str, form: int) -> dict[str, Any]:
    form_info = next((item for item in VERB_FORMS_CATALOG if item["form"] == form), None)
    if form_info is None:
        return _unsupported(root, form, "unsupported", f"form must be 1..10, got {form}")

    letters = _root_letters(root)
    if len(letters) != 3:
        return _unsupported(root, form, "unsupported", "root must have exactly 3 letters")

    root_type = classify_root_type(letters)
    if root_type == "unsupported":
        return _unsupported(root, form, root_type, "root could not be classified")

    supported_forms = _DERIVED_SUPPORT.get(root_type, set())
    if form not in supported_forms:
        supported = ", ".join(str(item) for item in sorted(supported_forms)) or "none"
        return _unsupported(
            root,
            form,
            root_type,
            f"Form {form} of a {root_type} root is not generated by the rule engine "
            f"(supported forms for this root type: {supported}).",
        )

    if form == 1:
        (
            past,
            present,
            imperative,
            past_passive,
            present_passive,
            past_forms,
            present_forms,
            imperative_forms,
            past_passive_forms,
            present_passive_forms,
        ) = _form_i_rows(root_type, letters)
    else:
        past, present, imperative, past_passive, present_passive = _sound_bases(letters, form)
        if root_type == "assimilated" and letters[0] == "و" and form == 4:
            present = _clean(present)
            past_passive = _clean(past_passive)
            present_passive = _clean(present_passive)
        past_forms = _past_regular(past)
        present_forms = _present_regular(present)
        imperative_forms = _imperative_regular(imperative)
        past_passive_forms = _past_regular(past_passive)
        present_passive_forms = _present_regular(present_passive)

    past_forms = [_clean(item) for item in past_forms]
    present_forms = [_clean(item) for item in present_forms]
    imperative_forms = [_clean(item) for item in imperative_forms]
    past_passive_forms = [_clean(item) for item in past_passive_forms]
    present_passive_forms = [_clean(item) for item in present_passive_forms]

    tables = [
        _table("past", "active", _rows(PAST_PRONOUNS, past_forms)),
        _table("past", "passive", _rows(PAST_PRONOUNS, past_passive_forms)),
        _table("present", "active", _rows(PAST_PRONOUNS, present_forms)),
        _table("present", "passive", _rows(PAST_PRONOUNS, present_passive_forms)),
        _table("imperative", "active", _rows(IMPERATIVE_PRONOUNS, imperative_forms)),
    ]

    notes: list[str] = []
    if form == 9:
        notes.append("Form IX is lexically restricted to colours and physical defects.")
    if root_type != "sound":
        notes.append(f"{root_type.capitalize()} root: supported forms are limited to {sorted(supported_forms)}.")

    return {
        "root": root,
        "form": form,
        "supported": True,
        "unsupported_reason": None,
        "root_type": root_type,
        "verified": False,
        "disclaimer": DISCLAIMER,
        "past": _clean(past_forms[0]),
        "present": _clean(present_forms[0]),
        "imperative": _clean(imperative_forms[0]),
        "verbal_noun_pattern": form_info["verbal_noun"],
        "form_name": form_info["name"],
        "tables": tables,
        "notes": notes,
    }
