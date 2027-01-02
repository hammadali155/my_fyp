from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.quran import NahwAnnotation, Surah, Verse, Word
from app.services.irab import Sentence, Statement, is_shown, state
from app.services.word_parts import Part, read_parts, split_word
from app.services.word_parts_seed import seed_word_parts
from app.services.word_pattern import derived_tag, form_number, word_pattern

SAMPLE = json.loads((Path(__file__).parent / "data" / "treebank_sample.json").read_text("utf-8"))
ROWS = [dict(zip(SAMPLE["columns"], row, strict=True)) for row in SAMPLE["rows"]]
TEXTS = {(surah, ayah, place): text for surah, ayah, place, text in SAMPLE["texts"]}
PARTS = read_parts(ROWS, TEXTS)
SENTENCES: dict[tuple[int, int], Sentence] = {}
_groups: dict[tuple[int, int], list[Part]] = defaultdict(list)
for _part in PARTS:
    _groups[(_part.surah, _part.sentence)].append(_part)
SENTENCES = {key: Sentence(parts) for key, parts in _groups.items()}


def said(surah: int, ayah: int, position: int, kind: str = "stem") -> Statement:
    part = next(
        p
        for p in PARTS
        if (p.surah, p.ayah, p.position, p.kind) == (surah, ayah, position, kind) and is_shown(p)
    )
    return state(part, SENTENCES[(part.surah, part.sentence)])


def test_parts_rebuild_every_word_exactly() -> None:
    words: dict[tuple[int, int, int], str] = defaultdict(str)
    for part in PARTS:
        if part.kind != "hidden":
            words[(part.surah, part.ayah, part.position)] += part.text
    assert words == {place: TEXTS[place] for place in words}
    assert len(words) > 100


def test_hamza_on_a_line_counts_as_a_letter() -> None:
    assert split_word("ٱلْـَٔاخِرِ", ["ٱلْ", "ءَاخِرِ"]) == ["ٱلْ", "ـَٔاخِرِ"]
    assert split_word("ٱلْكِتَٰبُ", ["ٱلْ", "قَلَمُ"]) is None


@pytest.mark.parametrize(
    ("place", "kind", "expected"),
    [
        ((1, 2, 1), "stem", "مبتدأ مرفوع"),
        ((1, 5, 1), "stem", "ضمير منفصل مبني في محل نصب مفعول به"),
        ((1, 5, 2), "stem", "فعل مضارع مرفوع"),
        ((1, 5, 2), "hidden", "ضمير مستتر تقديره «نحْنُ» مبني في محل رفع فاعل"),
        ((2, 3, 2), "suffix", "ضمير متصل مبني في محل رفع فاعل"),
        ((112, 1, 3), "stem", "خبر مرفوع"),
        ((112, 3, 2), "stem", "فعل مضارع مجزوم"),
        ((112, 3, 4), "hidden", "ضمير مستتر تقديره «هُوَ» مبني في محل رفع نائب فاعل"),
        ((112, 4, 4), "stem", "خبر «يكن» منصوب"),
        ((112, 4, 5), "stem", "اسم «يكن» مرفوع"),
    ],
)
def test_irab_of_known_words(place: tuple[int, int, int], kind: str, expected: str) -> None:
    statement = said(*place, kind=kind)
    assert statement.ar == expected
    assert statement.doubt is None


def test_particle_label_is_not_given_to_the_verb() -> None:
    statement = said(112, 3, 2)
    assert statement.role_key == "verb"
    assert "نفي" not in statement.ar
    assert "ناقص" in said(112, 4, 2).ar


def test_passive_verb_says_so() -> None:
    assert "مبني للمجهول" in said(112, 3, 4).ar


def test_relative_clause_is_explained() -> None:
    assert said(2, 3, 2).ar == "فعل مضارع مرفوع، والجملة صلة الموصول لا محل لها من الإعراب"


def test_case_ending_settles_two_conflicting_labels() -> None:
    fire = said(2, 80, 4)
    assert fire.ar == "فاعل مرفوع"
    assert fire.doubt is None


def test_subject_after_an_extra_preposition() -> None:
    assert said(35, 3, 9).ar.startswith("مبتدأ مجرور لفظًا، في محل رفع")


def test_feminine_plural_object_takes_kasra() -> None:
    assert said(46, 33, 7).ar == "مفعول به منصوب وعلامة نصبه الكسرة"


def test_idh_is_not_a_condition() -> None:
    assert said(2, 30, 2).ar == "فعل ماضٍ مبني، والجملة في محل جر مضاف إليه"


def test_contradiction_is_flagged_and_not_corrected() -> None:
    statement = said(7, 200, 9)
    assert statement.doubt is not None
    assert "does not fit" in statement.doubt


@pytest.mark.parametrize(
    ("pos", "form", "derived", "lemma", "root", "expected"),
    [
        ("V", 1, None, "قَالَ", "قول", "فَعَلَ"),
        ("V", 1, None, "حَسِبَ", "حسب", "فَعِلَ"),
        ("V", 4, None, "ءَامَنَ", "امن", "أَفْعَلَ"),
        ("N", 8, "ACT_PCPL", "مُتَّقِين", "وقي", "مُفْتَعِل"),
        ("N", 1, "PASS_PCPL", "مَغْضُوب", "غضب", "مَفْعُول"),
        ("N", None, None, "حَمْد", "حمد", "فَعْل"),
        ("PN", None, None, "ٱللَّه", "اله", None),
        ("N", None, None, "رَبّ", "ربب", None),
        ("P", None, None, "فِى", "ـ", None),
    ],
)
def test_pattern_is_stated_only_when_it_is_certain(
    pos: str, form: int | None, derived: str | None, lemma: str, root: str, expected: str | None
) -> None:
    assert word_pattern(pos, form, derived, lemma, root) == expected


def test_form_and_participle_are_read_from_the_stored_tags() -> None:
    assert form_number("(IV)", "V", None) == 4
    assert form_number("_", "V", None) == 1
    assert form_number("_", "N", None) is None
    features = {"segments": [{"features": "STEM|POS:N|PASS|PCPL|LEM:x"}]}
    assert derived_tag(features) == "PASS_PCPL"


@pytest.fixture
async def sample(db_session: AsyncSession) -> None:
    surah = Surah(
        id=112, number=112, name_arabic="x", name_transliteration="Al-Ikhlas",
        name_english="x", revelation_place="Makkah", verse_count=4,
    )
    db_session.add(surah)
    for ayah in (1, 3, 4):
        words = [text for (s, a, _), text in sorted(TEXTS.items()) if (s, a) == (112, ayah)]
        verse = Verse(surah_id=112, ayah_number=ayah, text_uthmani=" ".join(words))
        db_session.add(verse)
        await db_session.flush()
        for place, text in enumerate(words, start=1):
            word = Word(
                verse_id=verse.id, position=place, text_uthmani=text, root="ولد", lemma="وَلَدَ", pos_tag="V"
            )
            db_session.add(word)
            await db_session.flush()
            db_session.add(
                NahwAnnotation(
                    verse_id=verse.id, word_id=word.id, token_index=place, role="نفي", dep_type="neg"
                )
            )
    await seed_word_parts(db_session, ROWS)
    await db_session.commit()


async def test_verse_gives_each_word_its_parts(client: AsyncClient, sample: None) -> None:
    body = (await client.get("/api/v1/nahw/verse/112/3")).json()

    verb = body["tokens"][1]
    assert verb["role_ar"] == "نفي", "the source label is still reported as it is"
    assert verb["role_en"] == "Verb"
    assert [part["kind"] for part in verb["parts"]] == ["stem", "hidden"]
    assert verb["parts"][0]["is_main"] is True
    assert body["tokens"][2]["parts"][0]["kind"] == "prefix"


async def test_word_popup_has_no_raw_codes(
    client: AsyncClient, db_session: AsyncSession, sample: None
) -> None:
    from sqlalchemy import select

    word = (
        await db_session.execute(select(Word).where(Word.text_uthmani == TEXTS[(112, 3, 4)]))
    ).scalar_one()
    body = (await client.get(f"/api/v1/nahw/word/{word.id}")).json()
    facts = {fact["label"]: fact["value"] for fact in body["facts"]}

    assert facts["Root"] == "و ل د"
    assert facts["Voice"] == "Passive"
    assert facts["Person and number"] == "Third person, masculine, singular"
    assert not {"_", "M", "S", "ـ"} & set(facts.values())
    assert body["has_grammar"] is True


async def test_unknown_word_returns_404(client: AsyncClient, sample: None) -> None:
    assert (await client.get("/api/v1/nahw/word/999999")).status_code == 404


async def test_loading_twice_keeps_one_copy(db_session: AsyncSession, sample: None) -> None:
    from sqlalchemy import func, select

    from app.models.quran import WordPart

    count = select(func.count()).select_from(WordPart)
    before = (await db_session.execute(count)).scalar_one()
    await seed_word_parts(db_session, ROWS)
    assert (await db_session.execute(count)).scalar_one() == before > 0


async def test_tutor_reads_the_same_irab_as_the_app(
    db_session: AsyncSession, sample: None
) -> None:
    from app.services.tutor_context import TutorContextService

    text = (await TutorContextService(db_session).build(message="Explain 112:3")).text

    assert "فعل مضارع مجزوم" in text
    assert "(هُوَ, not written)" in text
    assert "role=نفي" not in text
