"""Very frequent words that have no root, grouped into lessons by use.

Members are (lemma, part-of-speech tags) as tagged in the corpus, or exact
standalone word texts for pronouns, whose corpus lemma is a placeholder. Only
the lesson titles are written here; words, meanings and ayat come from the corpus.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WordGroup:
    key: str
    title: str
    members: tuple[tuple[str, tuple[str, ...]], ...] = ()
    texts: tuple[str, ...] = ()
    extra_forms: bool = False


WORD_GROUPS: tuple[WordGroup, ...] = (
    WordGroup(
        "prepositions",
        "From, in, on and to",
        (("مِن", ("P",)), ("فِى", ("P",)), ("عَلَىٰ", ("P",)), ("إِلَىٰ", ("P",)), ("عَن", ("P",))),
    ),
    WordGroup(
        "emphasis",
        "Indeed, that and if",
        (("إِنّ", ("ACC",)), ("أَنّ", ("ACC",)), ("أَن", ("SUB",)), ("إِن", ("COND",))),
        extra_forms=True,
    ),
    WordGroup(
        "relatives",
        "Who and what",
        (("ٱلَّذِى", ("REL",)), ("مَا", ("REL",)), ("مَن", ("REL",))),
        extra_forms=True,
    ),
    WordGroup(
        "negation",
        "Saying no",
        (("لَا", ("NEG",)), ("مَا", ("NEG",)), ("لَم", ("NEG",)), ("لَن", ("NEG",))),
    ),
    WordGroup(
        "connectors",
        "Except, or, but and if",
        (("إِلَّا", ("RES", "EXP")), ("قَد", ("CERT",)), ("أَو", ("CONJ",)), ("بَل", ("RET",)), ("لَو", ("COND",))),
    ),
    WordGroup(
        "demonstratives",
        "This and that",
        (("ذَٰلِك", ("DEM",)), ("هَٰذَا", ("DEM",)), ("أُولَٰٓئِك", ("DEM",))),
        extra_forms=True,
    ),
    WordGroup(
        "pronouns",
        "He, they, you and we",
        texts=("هُوَ", "هُمْ", "هِىَ", "أَنتَ", "أَنتُمْ", "أَنَا۠", "نَحْنُ"),
    ),
    WordGroup(
        "time",
        "When and then",
        (("إِذَا", ("T",)), ("ثُمّ", ("CONJ",)), ("إِذ", ("T",)), ("لَمَّا", ("T",))),
    ),
)
