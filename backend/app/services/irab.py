"""State the i'rab of a word part from its treebank tags.

Every statement follows from the tags by a fixed rule. When the tags contradict
each other the statement is marked uncertain, with the reason, and is not
"corrected" by guessing.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from app.services.word_parts import HIDDEN, Part, letters_of

DAMMA = frozenset("\u064f\u064c")
KASRA = frozenset("\u0650\u064d")
FATHA, FATHATAN, KASRATAN = "\u064e", "\u064b", "\u064d"

CASE_AR = {"NOM": "مرفوع", "ACC": "منصوب", "GEN": "مجرور"}
CASE_EN = {"NOM": "nominative", "ACC": "accusative", "GEN": "genitive"}
PLACE_AR = {"NOM": "في محل رفع", "ACC": "في محل نصب", "GEN": "في محل جر"}
MOOD_AR = {None: "مرفوع", "SUBJ": "منصوب", "JUS": "مجزوم"}
MOOD_EN = {None: "indicative", "SUBJ": "subjunctive", "JUS": "jussive"}
MOOD_PLACE = {None: "في محل رفع", "SUBJ": "في محل نصب", "JUS": "في محل جزم"}
PERSON = {"1": "first person", "2": "second person", "3": "third person"}
GENDER = {"M": "masculine", "F": "feminine"}
NUMBER = {"S": "singular", "D": "dual", "P": "plural"}

INNA = {
    "إن": "إنّ",
    "أن": "أنّ",
    "كأن": "كأنّ",
    "لكن": "لكنّ",
    "لاكن": "لكنّ",
    "ليت": "ليت",
    "لعل": "لعلّ",
}
ROLES: dict[str, tuple[str, str, str, str | None]] = {
    "مبتدأ": ("mubtada", "مبتدأ", "Subject of a nominal sentence (mubtada)", "NOM"),
    "خبر": ("khabar", "خبر", "Predicate (khabar)", "NOM"),
    "فاعل": ("subject", "فاعل", "Doer (fa'il)", "NOM"),
    "نائب فاعل": ("naib_fail", "نائب فاعل", "Subject of a passive verb (na'ib fa'il)", "NOM"),
    "مفعول به": ("object", "مفعول به", "Object (maf'ul bihi)", "ACC"),
    "مفعول مطلق": ("absolute_object", "مفعول مطلق", "Absolute object (maf'ul mutlaq)", "ACC"),
    "المفعول لأجله": ("reason", "مفعول لأجله", "Object of reason (maf'ul li-ajlihi)", "ACC"),
    "مضاف إليه": ("mudaf_ilayhi", "مضاف إليه", "Possessor (mudaf ilayhi)", "GEN"),
    "مجرور": ("genitive", "اسم مجرور", "Noun after a preposition", "GEN"),
    "حال": ("circumstantial", "حال", "State (hal)", "ACC"),
    "تمييز": ("specifier", "تمييز", "Specifier (tamyiz)", "ACC"),
    "مستثني": ("exception", "مستثنى", "Excepted noun (mustathna)", None),
    "صفة": ("adjective", "صفة", "Adjective (sifa)", None),
    "معطوف": ("conjoined", "معطوف", "Joined by a conjunction (ma'tuf)", None),
    "بدل": ("appositive", "بدل", "Substitute (badal)", None),
    "بيان": ("appositive", "عطف بيان", "Explanatory apposition ('atf bayan)", None),
    "توكيد": ("emphasis", "توكيد", "Emphasis (tawkid)", None),
    "منادى": ("vocative", "منادى", "The one being called (munada)", None),
    "مركب": ("compound", "جزء من عدد مركب", "Part of a compound number", None),
}
KINDS: dict[str, tuple[str, str]] = {
    "DET": ("ال التعريف", "Definite article (al-)"),
    "P": ("حرف جر", "Preposition"),
    "CONJ": ("حرف عطف", "Conjunction"),
    "REM": ("حرف استئناف", "Resumption particle"),
    "NEG": ("حرف نفي", "Negative particle"),
    "ACC": ("حرف مشبه بالفعل", "Particle of the inna family"),
    "EMPH": ("لام التوكيد", "Emphatic lam"),
    "COND": ("أداة شرط", "Conditional word"),
    "SUB": ("حرف مصدري", "Subordinating particle"),
    "RES": ("أداة حصر", "Restriction particle"),
    "INTG": ("أداة استفهام", "Question word"),
    "CERT": ("حرف تحقيق", "Particle of certainty"),
    "VOC": ("حرف نداء", "Vocative particle"),
    "RSLT": ("حرف واقع في جواب الشرط", "Particle that opens the answer to a condition"),
    "PRO": ("حرف نهي", "Particle of prohibition"),
    "PRP": ("لام التعليل", "Lam of purpose"),
    "CIRC": ("واو الحال", "Waw that opens a clause of state"),
    "SUP": ("حرف زائد", "Extra particle"),
    "PREV": ("ما الكافة", "Ma that stops the governing particle"),
    "RET": ("حرف إضراب", "Particle of turning away"),
    "FUT": ("حرف استقبال", "Future particle"),
    "EXP": ("أداة استثناء", "Exception word"),
    "CAUS": ("فاء السببية", "Fa of cause"),
    "INC": ("حرف ابتداء", "Inceptive particle"),
    "IMPV": ("لام الأمر", "Lam of command"),
    "EXL": ("حرف تفصيل", "Particle of detail"),
    "AMD": ("حرف استدراك", "Particle of correction"),
    "INT": ("حرف تفسير", "Particle of explanation"),
    "ANS": ("حرف جواب", "Answer particle"),
    "EXH": ("حرف تحضيض", "Particle of urging"),
    "SUR": ("حرف مفاجأة", "Particle of surprise"),
    "AVR": ("حرف ردع", "Particle of rebuke"),
    "INL": ("حروف مقطعة", "Separate letters that open a surah"),
    "EQ": ("حرف تسوية", "Particle of equality"),
    "COM": ("واو المعية", "Waw of accompaniment"),
    "N": ("اسم", "Noun"),
    "PN": ("اسم علم", "Proper noun"),
    "ADJ": ("اسم", "Noun"),
    "IMPN": ("اسم فعل", "Verbal noun of command"),
    "DEM": ("اسم إشارة", "Demonstrative"),
    "REL": ("اسم موصول", "Relative pronoun"),
    "T": ("ظرف زمان", "Adverb of time"),
    "LOC": ("ظرف مكان", "Adverb of place"),
}
NOUNS = frozenset({"N", "PN", "ADJ"})
ADVERBS = frozenset({"T", "LOC"})
FIXED_NOUNS = frozenset({"PRON", "DEM", "REL", "INTG", "COND"})
CLAUSE_PARTICLES = frozenset(
    {"NEG", "CERT", "PRO", "INTG", "RET", "AMD", "EXH", "FUT", "INC", "AVR", "IMPV", "EQ", "RES"}
)
PARTICLE_LINKS = frozenset(
    {"نفي", "تحقيق", "نهي", "استفهام", "اضراب", "استدراك", "تحضيض", "ابتداء", "ردع", "أمر", "تسوية", "حصر"}
)
RELATIONS = {
    "Subj": "فاعل",
    "Obj": "مفعول به",
    "Pass": "نائب فاعل",
    "Poss": "مضاف إليه",
    "cog": "مفعول مطلق",
    "circ": "حال",
    "Spec": "تمييز",
    "Pred": "خبر",
}
CLAUSES: dict[str, tuple[str, str]] = {
    "خبر": ("والجملة في محل رفع خبر", "the clause is the predicate (khabar)"),
    "مفعول به": ("والجملة في محل نصب مفعول به", "the clause is the object"),
    "حال": ("والجملة في محل نصب حال", "the clause is a state (hal)"),
    "مضاف إليه": ("والجملة في محل جر مضاف إليه", "the clause completes the adverb before it"),
    "صفة": ("والجملة صفة لما قبلها", "the clause describes the noun before it"),
    "معطوف": ("والجملة معطوفة على ما قبلها", "the clause is joined to the one before it"),
    "شرط": ("وهو فعل الشرط", "it is the condition"),
    "جواب الشرط": ("والجملة جواب الشرط", "the clause is the answer to the condition"),
    "جواب أمر": ("وهو جواب الأمر", "it is the answer to the command"),
    "بدل": ("والجملة بدل مما قبلها", "the clause stands in place of what came before"),
    "تفسير": ("والجملة تفسيرية", "the clause explains what came before"),
}
DERIVED = {
    "ACT_PCPL": ("اسم فاعل", "active participle"),
    "PASS_PCPL": ("اسم مفعول", "passive participle"),
    "VN": ("مصدر", "verbal noun"),
}


@dataclass(frozen=True)
class Statement:
    ar: str
    en: str
    role_key: str
    role_en: str
    doubt: str | None = None


def role_of(label: str | None) -> tuple[str, str, str, str | None] | None:
    """Return (key, Arabic, English, expected case) of a noun role, or None."""
    if label is None:
        return None
    if label in ROLES:
        return ROLES[label]
    first, _, governor = label.partition(" ")
    if first not in ("اسم", "خبر") or not governor:
        return None
    is_ism = first == "اسم"
    word = "Subject" if is_ism else "Predicate"
    if governor in INNA:
        name = INNA[governor]
        return (
            "ism_inna" if is_ism else "khabar",
            f"{first} {name}",
            f"{word} of {name}",
            "ACC" if is_ism else "NOM",
        )
    if governor in ("لا", "ما"):
        return "ism_particle" if is_ism else "khabar", f"{first} {governor}", f"{word} of {governor}", None
    return (
        "ism_kana" if is_ism else "khabar",
        f"{first} «{governor}»",
        f"{word} of «{governor}»",
        "NOM" if is_ism else "ACC",
    )


class Sentence:
    """The parts of one treebank sentence and how they depend on each other."""

    def __init__(self, parts: Sequence[Part]) -> None:
        self.parts = {part.token: part for part in parts}
        self.children: dict[int, list[Part]] = defaultdict(list)
        for part in parts:
            if part.head != part.token:
                self.children[part.head].append(part)

    def head(self, part: Part) -> Part | None:
        return None if part.head == part.token else self.parts.get(part.head)

    def has_khabar(self, part: Part) -> bool:
        return any(child.role == "خبر" for child in self.children[part.token])

    def word(self, part: Part) -> list[Part]:
        return [
            item
            for item in self.parts.values()
            if (item.surah, item.ayah, item.position) == (part.surah, part.ayah, part.position)
            and item.kind != HIDDEN
        ]

    def before(self, part: Part) -> Part | None:
        """Return the written part just before this one, passing over al-."""
        token = part.token - 1
        while token in self.parts and self.parts[token].pos == "DET":
            token -= 1
        return self.parts.get(token)

    def name(self, part: Part) -> str:
        """Return the whole word a part belongs to, without joined particles."""
        if part.kind != "stem":
            return part.text
        word = self.word(part)
        return "".join(
            item.text for item in word if item.kind != "prefix" or item.pos == "DET"
        )

    def clause_link(self, part: Part) -> tuple[str | None, Part | None]:
        """Follow particles such as لم up to the role of the whole clause."""
        label, head = part.role, self.head(part)
        seen = {part.token}
        while (
            head is not None
            and head.token not in seen
            and head.pos in CLAUSE_PARTICLES
            and label in PARTICLE_LINKS
        ):
            seen.add(head.token)
            label, head = head.role, self.head(head)
        return label, head


def _features(part: Part) -> str:
    return ", ".join(
        value
        for value in (
            PERSON.get(part.person or ""),
            GENDER.get(part.gender or ""),
            NUMBER.get(part.number or ""),
        )
        if value
    )


def _clause(part: Part, sentence: Sentence) -> tuple[str, str]:
    label, head = sentence.clause_link(part)
    if label == "صلة" and head is not None:
        if head.pos == "REL":
            return (
                "والجملة صلة الموصول لا محل لها من الإعراب",
                f"the clause completes «{sentence.name(head)}»",
            )
        return "والجملة صلة الحرف المصدري", f"the clause completes «{sentence.name(head)}»"
    if head is not None and head.pos == "T" and _plain(head.text).startswith("إذ"):
        if label == "شرط":
            return CLAUSES["مضاف إليه"]
        if label == "جواب الشرط" and _plain(head.text) == "إذ":
            return "", ""
    if label in CLAUSES:
        return CLAUSES[label]
    role = role_of(label)
    if role is not None and label is not None and label.startswith("خبر ") and role[3]:
        return f"والجملة {PLACE_AR[role[3]]} {role[1]}", f"the clause is the {role[2].lower()}"
    return "", ""


def _verb(part: Part, sentence: Sentence) -> Statement:
    passive = part.voice == "PASS"
    complements = sentence.children[part.token]
    incomplete = part.group in ("kaAn", "kaAd") and any(
        (child.role or "").startswith(("اسم ", "خبر ")) for child in complements
    )
    word = sentence.word(part)
    energetic = any(item.pos == "EMPH" and item.kind == "suffix" for item in word)
    women = part.gender == "F" and part.number == "P" and part.person in ("2", "3")
    if part.tense == "PERF":
        ar, en = "فعل ماضٍ", "Past tense verb"
        state_ar, state_en = "مبني", ""
    elif part.tense == "IMPV":
        ar, en = "فعل أمر", "Command verb"
        state_ar, state_en = "مبني", ""
    elif part.tense == "IMPF":
        ar, en = "فعل مضارع", "Present tense verb"
        if energetic:
            state_ar, state_en = "مؤكد بالنون", "with the emphatic nun"
        elif women:
            state_ar, state_en = f"مبني {MOOD_PLACE[part.mood]}", MOOD_EN[part.mood]
        else:
            state_ar, state_en = MOOD_AR[part.mood], f"{MOOD_EN[part.mood]} ({_latin(part.mood)})"
    else:
        ar, en, state_ar, state_en = "فعل", "Verb", "", ""
    if incomplete:
        ar, en = f"{ar} ناقص", f"{en} that needs a subject and a predicate"
    if passive:
        state_ar, en = f"{state_ar} للمجهول" if state_ar == "مبني" else f"{state_ar} مبني للمجهول", f"{en}, passive"
    clause_ar, clause_en = _clause(part, sentence)
    return Statement(
        ar="، ".join(item for item in (f"{ar} {state_ar}".strip(), clause_ar) if item),
        en="; ".join(
            item
            for item in (", ".join(x for x in (en, state_en, _features(part)) if x), clause_en)
            if item
        ),
        role_key="verb",
        role_en="Verb",
    )


def _plain(text: str) -> str:
    return "".join(letter[0] for letter in letters_of(text)).replace("ٱ", "ا")


def _is_sound_feminine(text: str) -> bool:
    """Tell whether a word ends in -at, also when the alif is a small one."""
    letters = letters_of(text)
    return len(letters) > 2 and letters[-1][0] == "ت" and (
        letters[-2][0] == "ا" or "\u0670" in letters[-2]
    )


def ending_allows(part: Part, sentence: Sentence, case: str) -> bool:
    """Tell whether the verified spelling of a noun can carry this case.

    Some endings hide the case: before the pronoun "my", on a final alif
    maqsura, and where two cases are written alike.
    """
    after = sentence.parts.get(part.token + 1)
    if (
        after is not None
        and (after.kind, after.pos, after.person) == ("suffix", "PRON", "1")
        and after.number != "P"
    ):
        return True
    letters = letters_of(part.text)
    plain = _plain(part.text)
    last = letters[-1]
    marks = set(last[1:])
    if part.number in ("P", "D"):
        if plain.endswith("ين") and len(letters) > 3:
            return case != "NOM"
        if plain.endswith("ون") or (part.number == "D" and plain.endswith("ان")):
            return case == "NOM"
    if plain.endswith("ا") and len(letters) > 1 and FATHATAN in letters[-2]:
        return case == "ACC"
    if plain[-1] in "ىا" and not marks & (DAMMA | KASRA | {FATHA, FATHATAN}):
        return True
    if marks & DAMMA:
        return case == "NOM"
    if marks & KASRA:
        if _is_sound_feminine(part.text):
            return case != "NOM"
        return case == "GEN" or (KASRATAN in marks and part.derived == "ACT_PCPL" and case == "NOM")
    if FATHATAN in marks:
        return case == "ACC"
    if FATHA in marks:
        before = sentence.parts.get(part.token - 1)
        return case == "ACC" or (case == "GEN" and not (before and before.pos == "DET"))
    return True


def _link(head: Part, sentence: Sentence) -> tuple[str, str]:
    if head.kind != HIDDEN:
        name = sentence.name(head)
        return f"بـ«{name}»", f"«{name}»"
    role = role_of(head.role)
    if role is None:
        return "بمحذوف", "an unwritten word"
    return f"بمحذوف {role[1]}", f"an unwritten {role[2][0].lower()}{role[2][1:]}"


def _latin(mood: str | None) -> str:
    return {None: "marfu'", "SUBJ": "mansub", "JUS": "majzum"}[mood]


def _follows_extra_min(part: Part, sentence: Sentence) -> bool:
    """An indefinite noun after مِن can still be the subject of its sentence."""
    before = sentence.before(part)
    return (
        part.indefinite
        and before is not None
        and before.pos in ("P", "SUP")
        and _plain(before.text) == "من"
    )


def _nominal_role(
    part: Part, sentence: Sentence
) -> tuple[tuple[str, str, str, str | None] | None, tuple[str, str], str | None]:
    """Return (role, clause note, doubt) of a noun or pronoun."""
    label = part.role
    role = role_of(label)
    fits = role is not None and part.case not in (None, "NOM") and role[3] in (None, part.case)
    if sentence.has_khabar(part) and (not fits or _follows_extra_min(part, sentence)):
        return ROLES["مبتدأ"], _clause(part, sentence), None
    english = RELATIONS.get(part.relation or "")
    head = sentence.head(part)
    if head is not None and head.pos == "V" and {label, english} <= {"فاعل", "نائب فاعل"}:
        actual = "نائب فاعل" if head.voice == "PASS" else "فاعل"
        if actual in (label, english):
            return ROLES[actual], ("", ""), None
        return role, ("", ""), "The verb is passive but the source calls this its doer."
    if role is not None and english is not None and english != label:
        other = ROLES[english]
        if part.case is not None and part.case == other[3] and part.case != role[3]:
            return other, ("", ""), None
        if part.case != role[3]:
            return role, ("", ""), "The two role labels in the source disagree."
    return role, ("", ""), None


def _noun(part: Part, sentence: Sentence) -> Statement:
    role, (clause_ar, clause_en), doubt = _nominal_role(part, sentence)
    head = sentence.head(part)
    kind_ar, kind_en = KINDS[part.pos]
    case = part.case
    state_ar = CASE_AR.get(case or "", "")
    state_en = CASE_EN.get(case or "", "")
    if role is None:
        ar, en, key, role_en = kind_ar, kind_en, "other", kind_en
        if part.role == "متعلق" and head is not None:
            link_ar, link_en = _link(head, sentence)
            ar, en = f"{kind_ar} متعلق {link_ar}", f"{kind_en} linked to {link_en}"
            if case == "ACC":
                key, role_en = "adverb", "Linked noun"
        else:
            doubt = "The source gives this word a case but no clear role."
    else:
        key, ar, en, expected = role
        role_en = en
        if key == "conjoined" and head is not None and head.kind != HIDDEN:
            name = sentence.name(head)
            ar, en = f"معطوف على «{name}»", f"Joined to «{name}» (ma'tuf)"
        elif key == "adjective" and head is not None and head.kind != HIDDEN:
            name = sentence.name(head)
            ar, en = f"صفة لـ«{name}»", f"Adjective of «{name}»"
        if key == "vocative" and case == "NOM":
            state_ar, state_en = "مبني على الضم في محل نصب", "fixed on damma, in an accusative place"
        elif part.role == "اسم لا" and case == "ACC" and part.indefinite is False:
            state_ar, state_en = "في محل نصب", "in an accusative place"
        elif key == "genitive":
            state_ar = "" if case == "GEN" else state_ar
        elif expected is not None and case is not None and case != expected:
            before = sentence.before(part)
            if case == "GEN" and before is not None and before.pos in ("P", "SUP"):
                state_ar = f"مجرور لفظًا، {PLACE_AR[expected]}"
                state_en = f"genitive in form, {CASE_EN[expected]} in place"
            elif ending_allows(part, sentence, expected):
                state_ar, state_en = CASE_AR[expected], CASE_EN[expected]
            else:
                doubt = doubt or (
                    f"The source calls this «{ar}» but marks it {CASE_AR[case]}, "
                    f"which does not fit."
                )
    if state_ar == CASE_AR["ACC"] and _is_sound_feminine(part.text) and KASRA & set(part.text[-2:]):
        state_ar += " وعلامة نصبه الكسرة"
    derived = DERIVED.get(part.derived or "")
    return Statement(
        ar="، ".join(x for x in (f"{ar} {state_ar}".strip(), derived and derived[0], clause_ar) if x),
        en="; ".join(
            x
            for x in (
                ", ".join(x for x in (en, state_en, derived and derived[1]) if x),
                clause_en,
            )
            if x
        ),
        role_key=key,
        role_en=role_en,
        doubt=doubt,
    )


def _fixed(part: Part, sentence: Sentence) -> Statement:
    role, (clause_ar, clause_en), doubt = _nominal_role(part, sentence)
    if part.pos == "PRON":
        if part.kind == HIDDEN:
            kind_ar, kind_en = f"ضمير مستتر تقديره «{part.text}»", f"Hidden pronoun «{part.text}»"
        elif len(sentence.word(part)) > 1 and part.part > 1 and not _only_prefixes(part, sentence):
            kind_ar, kind_en = "ضمير متصل", "Attached pronoun"
            if not part.text and part.person == "1":
                kind_ar, kind_en = "ياء المتكلم، ضمير متصل", "The pronoun «my», attached"
        else:
            kind_ar, kind_en = "ضمير منفصل", "Separate pronoun"
    else:
        kind_ar, kind_en = KINDS[part.pos]
    features = _features(part)
    if part.pos in ("INTG", "COND"):
        return Statement(
            ar="، ".join(x for x in (kind_ar, clause_ar) if x),
            en=kind_en,
            role_key="interrogative" if part.pos == "INTG" else "condition",
            role_en=kind_en,
        )
    expected = role[3] if role else None
    if role is None or expected is None:
        key, role_en = (role[0], role[2]) if role else ("other", kind_en)
        tail_ar = role[1] if role else ""
        ar = f"{kind_ar} مبني{'، ' + tail_ar if tail_ar else ''}"
        en = ", ".join(x for x in (kind_en, role[2] if role else None, features) if x)
        if role is None and part.role not in (None, "متعلق", "NonRel"):
            doubt = doubt or "The source does not give this word a clear role."
        return Statement(ar=ar, en=en, role_key=key, role_en=role_en, doubt=doubt)
    role_en = "after a preposition" if role[0] == "genitive" else role[2]
    return Statement(
        ar="، ".join(
            x
            for x in (
                f"{kind_ar} مبني {PLACE_AR[expected]} {role[1]}".replace("جر اسم مجرور", "جر بحرف الجر"),
                clause_ar,
            )
            if x
        ),
        en="; ".join(
            x for x in (", ".join(x for x in (kind_en, role_en, features) if x), clause_en) if x
        ),
        role_key=role[0],
        role_en=role_en,
        doubt=doubt,
    )


def _only_prefixes(part: Part, sentence: Sentence) -> bool:
    before = [item for item in sentence.word(part) if item.part < part.part]
    return all(item.kind == "prefix" and item.pos != "P" for item in before)


def _adverb(part: Part, sentence: Sentence) -> Statement:
    kind_ar, kind_en = KINDS[part.pos]
    head = sentence.head(part)
    state_ar, state_en = CASE_AR.get(part.case or "", ""), CASE_EN.get(part.case or "", "")
    link_ar = link_en = ""
    if part.role == "متعلق" and head is not None:
        target_ar, target_en = _link(head, sentence)
        link_ar, link_en = f"متعلق {target_ar}", f"linked to {target_en}"
    return Statement(
        ar=" ".join(x for x in (kind_ar, state_ar, link_ar) if x),
        en=", ".join(x for x in (kind_en, state_en, link_en) if x),
        role_key="adverb",
        role_en=kind_en,
    )


def _particle(part: Part, sentence: Sentence) -> Statement:
    ar, en = KINDS.get(part.pos, ("حرف", "Particle"))
    if part.pos == "EMPH" and part.kind == "suffix":
        ar, en = "نون التوكيد", "Emphatic nun"
    head = sentence.head(part)
    if part.pos == "P" and part.role == "متعلق" and head is not None:
        link_ar, link_en = _link(head, sentence)
        ar += f"، والجار والمجرور متعلقان {link_ar}"
        en += f", linked to {link_en}"
    elif part.pos not in ("DET", "P", "INL"):
        clause_ar, clause_en = "", ""
        if part.pos in ("NEG", "ACC", "CERT", "SUB") and not any(
            child.pos == "V" for child in sentence.children[part.token]
        ):
            clause_ar, clause_en = _clause(part, sentence)
        ar = "، ".join(x for x in (ar, clause_ar) if x)
        en = "; ".join(x for x in (en, clause_en) if x)
    return Statement(ar=ar, en=en, role_key="particle", role_en=en.split(",")[0].split(";")[0])


def state(part: Part, sentence: Sentence) -> Statement:
    """State the i'rab of one part."""
    if part.pos == "V":
        return _verb(part, sentence)
    if part.pos in NOUNS:
        return _noun(part, sentence)
    if part.pos in ADVERBS:
        return _adverb(part, sentence)
    if part.pos in FIXED_NOUNS:
        return _fixed(part, sentence)
    return _particle(part, sentence)


def is_shown(part: Part) -> bool:
    """Show written parts and hidden pronouns; other unwritten words only appear in links."""
    return part.kind != HIDDEN or part.pos == "PRON"


def main_part(parts: Sequence[Part]) -> Part:
    """Return the part that names the word: its stem, or else its last part."""
    stems = [part for part in parts if part.kind == "stem"]
    nominal = [part for part in stems if part.pos in NOUNS | {"V"}]
    return (nominal or stems or list(parts))[0]
