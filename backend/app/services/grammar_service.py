from __future__ import annotations

from collections import defaultdict
from dataclasses import fields

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.pos_labels import pos_label
from app.models.quran import Surah, Verse, Word, WordPart
from app.schemas.nahw import WordFact, WordGrammarResponse, WordPartInfo
from app.services.irab import (
    DERIVED,
    GENDER,
    NUMBER,
    PERSON,
    Sentence,
    is_shown,
    main_part,
    state,
)
from app.services.word_parts import Part
from app.services.word_pattern import ROMAN, word_pattern

TENSES = {"PERF": "Past", "IMPF": "Present", "IMPV": "Command"}
CHANGED_NAMES = {"surah": "surah_number", "ayah": "ayah_number"}


def to_part(row: WordPart) -> Part:
    return Part(
        **{item.name: getattr(row, CHANGED_NAMES.get(item.name, item.name)) for item in fields(Part)}
    )


class GrammarService:
    """Serve the i'rab of whole words from the stored word parts."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def _sentences(self, verse_id: int) -> tuple[list[Part], dict[int, Sentence]]:
        here = (
            select(WordPart.surah_number, WordPart.sentence)
            .where(WordPart.verse_id == verse_id)
            .distinct()
            .subquery()
        )
        rows = (
            await self.db.execute(
                select(WordPart)
                .join(
                    here,
                    (here.c.surah_number == WordPart.surah_number)
                    & (here.c.sentence == WordPart.sentence),
                )
                .order_by(WordPart.sentence, WordPart.token)
            )
        ).scalars().all()
        groups: dict[int, list[Part]] = defaultdict(list)
        own: list[Part] = []
        for row in rows:
            part = to_part(row)
            groups[part.sentence].append(part)
            if row.verse_id == verse_id:
                own.append(part)
        return own, {number: Sentence(parts) for number, parts in groups.items()}

    async def verse_parts(
        self, verse_id: int, position: int | None = None
    ) -> dict[int, tuple[Part, list[WordPartInfo]]]:
        """Return each word's main part and the i'rab of all its parts."""
        own, sentences = await self._sentences(verse_id)
        words: dict[int, list[Part]] = defaultdict(list)
        for part in own:
            if is_shown(part) and position in (None, part.position):
                words[part.position].append(part)
        result: dict[int, tuple[Part, list[WordPartInfo]]] = {}
        for place, parts in words.items():
            parts.sort(key=lambda item: item.part)
            written = [item for item in parts if item.kind != "hidden"]
            if not written:
                continue
            infos = []
            for part in parts:
                said = state(part, sentences[part.sentence])
                infos.append(
                    WordPartInfo(
                        text=part.text,
                        kind=part.kind,
                        irab_ar=said.ar,
                        irab_en=said.en,
                        role_key=said.role_key,
                        role_en=said.role_en,
                        doubt=said.doubt,
                        is_main=part is main_part(written),
                    )
                )
            result[place] = main_part(written), infos
        return result

    async def word(self, word_id: int) -> WordGrammarResponse:
        found = (
            await self.db.execute(
                select(Word, Verse.ayah_number, Surah.number)
                .join(Verse, Verse.id == Word.verse_id)
                .join(Surah, Surah.id == Verse.surah_id)
                .where(Word.id == word_id)
            )
        ).first()
        if found is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Word not found")
        word, ayah_number, surah_number = found
        main, parts = (await self.verse_parts(word.verse_id, word.position)).get(
            word.position, (None, [])
        )
        return WordGrammarResponse(
            word_id=word.id,
            surah_number=surah_number,
            ayah_number=ayah_number,
            text_uthmani=word.text_uthmani,
            translation_en=word.translation_en,
            has_grammar=main is not None,
            facts=_facts(word, main),
            parts=parts,
        )


def _facts(word: Word, main: Part | None) -> list[WordFact]:
    """List what is known about a word; unknown facts are left out."""
    root = (word.root or "").replace("ـ", "").replace("ا", "أ")
    lemma = word.lemma if word.lemma not in (None, "ـ", "_") else None
    facts = [
        ("Type", pos_label(word.pos_tag)),
        ("Root", " ".join(root) or None),
        ("Dictionary form", lemma),
    ]
    if main is not None:
        derived = DERIVED.get(main.derived or "")
        form = f"Form {ROMAN[main.form - 1]}" if main.form and main.form <= 10 else None
        person = [
            PERSON.get(main.person or ""),
            GENDER.get(main.gender or ""),
            NUMBER.get(main.number or ""),
        ]
        named = ", ".join(item for item in person if item)
        facts += [
            ("Noun kind", derived[1].capitalize() if derived else None),
            ("Tense", TENSES.get(main.tense or "")),
            ("Voice", "Passive" if main.voice == "PASS" else None),
            ("Verb form", form),
            ("Pattern", word_pattern(main.pos, main.form, main.derived, lemma, word.root)),
            ("Person and number" if main.person else "Gender and number", named.capitalize() or None),
        ]
    return [WordFact(label=label, value=value) for label, value in facts if value]
