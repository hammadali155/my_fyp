from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.quran import Surah, Verse, Word
from app.models.srs import SRSCard
from app.services.word_texts import align_words, same_vowels, verified_texts

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "repair_word_texts.py"
spec = importlib.util.spec_from_file_location("repair_word_texts", SCRIPT)
assert spec and spec.loader
script = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = script
spec.loader.exec_module(script)


def test_stripped_words_are_restored_from_the_verse():
    assert align_words("قَالَ سَوْفَ أَسْتَغْفِرُ لَكُمْ", ["قال", "سوْف", "أسْتغْفرُ", "لكُمْ"]) == [
        "قَالَ", "سَوْفَ", "أَسْتَغْفِرُ", "لَكُمْ",
    ]


def test_pause_marks_are_dropped_and_the_opening_basmala_skipped():
    verse = "بِسْمِ ٱللَّهِ ٱلرَّحْمَٰنِ ٱلرَّحِيمِ قُلْ هُوَۚ ٱللَّهُ"
    assert align_words(verse, ["قُلْ", "هُو", "اللهُ"], first_ayah=True) == ["قُلْ", "هُوَ", "ٱللَّهُ"]


def test_small_seen_belongs_to_the_word():
    assert align_words("وَيَبْصُۜطُ", ["ويبْصُطُ"]) == ["وَيَبْصُۜطُ"]


def test_two_verse_tokens_may_form_one_word():
    assert align_words("بَعْدَ مَا قَالَ", ["بعْدما", "قال"]) == ["بَعْدَ مَا", "قَالَ"]


def test_verse_that_does_not_line_up_is_refused():
    assert align_words("قَالَ سَوْفَ", ["قال"]) is None
    assert align_words("قَالَ سَوْفَ", ["قال", "رب"]) is None


def test_second_source_must_agree_on_the_vowels():
    assert same_vowels("قَالَ", ["qaAla"])
    assert same_vowels("ٱلْـَٔاخِرَةِ", ["{lo", "'aAxirapi"])
    assert same_vowels("لَهُۥ", ["la", "hu,"])
    assert not same_vowels("قُلْ", ["qaAla"])


def test_small_yeh_and_silent_seat_are_notation_not_vowels():
    assert same_vowels("يُحْـِۧىَ", ["yuHo.iYa"])
    assert same_vowels("بِهِۦ", ["bi", "hi."])
    assert same_vowels("يَٰصَٰحِبَىِ", ["ya`", "SaY`HibaYi"])
    assert not same_vowels("يُحْـَۧىَ", ["yuHo.iYa"])


def test_only_words_backed_by_both_sources_are_returned():
    words = [("قال", ["qaAla"]), ("سوْف", ["suwfa"])]
    assert verified_texts("قَالَ سَوْفَ", words) == ["قَالَ", None]


async def _seed(db: AsyncSession, user_id: int) -> tuple[Word, SRSCard, SRSCard]:
    db.add(
        Surah(
            id=12, number=12, name_arabic="يوسف", name_transliteration="Yusuf",
            name_english="Joseph", revelation_place="Makkah", verse_count=111,
        )
    )
    await db.flush()
    db.add(Verse(id=98, surah_id=12, ayah_number=98, text_uthmani="قَالَ سَوْفَ سُوٓءُ"))
    await db.flush()
    rows = [("قال", "qaAla"), ("سوْف", "suwfa"), ("سُوءُ", "suw^'u")]
    words = [
        Word(
            verse_id=98, position=index, text_uthmani=text,
            features_json={"segments": [{"form": form}]},
        )
        for index, (text, form) in enumerate(rows, start=1)
    ]
    db.add_all(words)
    await db.flush()
    copied = SRSCard(user_id=user_id, item_type="vocabulary", front="قال", back="said", word_id=words[0].id)
    custom = SRSCard(user_id=user_id, item_type="vocabulary", front="my note", back="x", word_id=words[0].id)
    db.add_all([copied, custom])
    await db.commit()
    return words[0], copied, custom


async def test_repair_reports_first_and_changes_only_when_applied(
    db_session: AsyncSession, registered_user: dict
) -> None:
    word, copied, custom = await _seed(db_session, int(registered_user["user"]["id"]))
    report = await script.repair(db_session, apply=False)
    assert (report.changed, report.unconfirmed, report.cards) == (2, 1, 1)
    await db_session.refresh(word)
    assert word.text_uthmani == "قال"

    await script.repair(db_session, apply=True)
    await db_session.commit()
    for item in (word, copied, custom):
        await db_session.refresh(item)
    assert word.text_uthmani == "قَالَ"
    assert copied.front == "قَالَ"
    assert custom.front == "my note"
    stored = (await db_session.execute(select(Word.text_uthmani).order_by(Word.position))).scalars().all()
    assert stored == ["قَالَ", "سوْف", "سُوٓءُ"]

    again = await script.repair(db_session, apply=False)
    assert (again.changed, again.cards) == (0, 0)
