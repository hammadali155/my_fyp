from __future__ import annotations

from bisect import bisect_right
from typing import cast

from fastapi import HTTPException, status
from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute, joinedload, selectinload
from sqlalchemy.orm.attributes import set_committed_value

from app.core.logging import get_logger
from app.db.quran_metadata import JUZ_STARTS
from app.db.seed_data import SURAHS_DATA
from app.models.quran import Surah, Verse, Word
from app.schemas.quran import JuzSummaryItem, SearchMatchItem
from app.services.morphology_service import normalize_arabic

logger = get_logger("services.quran")

# The only vowel marks that occur in the Imlaei text.
IMLAEI_MARKS = "\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0670"
LETTER_VARIANTS = (("إأآٱ", "ا"), ("ة", "ه"), ("ى", "ي"))


def _is_arabic(text: str) -> bool:
    return any("\u0600" <= ch <= "\u06ff" for ch in text)


def _is_latin(text: str) -> bool:
    return any(ch.isascii() and ch.isalpha() for ch in text)


def _previous_verse(surah_number: int, ayah_number: int) -> tuple[int, int]:
    if ayah_number > 1:
        return surah_number, ayah_number - 1
    counts = {
        cast(int, surah["number"]): cast(int, surah["verse_count"])
        for surah in SURAHS_DATA
    }
    previous = surah_number - 1
    if previous < 1:
        return 1, 1
    return previous, counts[previous]


def _text_match(column: InstrumentedAttribute[str | None], query: str) -> ColumnElement[bool]:
    return column.icontains(query, autoescape=True)


def _arabic_match(query: str) -> ColumnElement[bool]:
    """Compare the spelling the way normalize_arabic does, inside the database."""
    text: ColumnElement[str] = func.coalesce(Verse.text_imlaei, "")
    for mark in IMLAEI_MARKS:
        text = func.replace(text, mark, "")
    for letters, plain in LETTER_VARIANTS:
        for letter in letters:
            text = func.replace(text, letter, plain)
    return text.contains(normalize_arabic(query), autoescape=True)


class QuranService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_surahs(self) -> list[Surah]:
        logger.debug("Fetching all surahs")
        stmt = select(Surah).order_by(Surah.number.asc())
        result = await self.db.execute(stmt)
        surahs = list(result.scalars().all())
        logger.debug("Found %d surahs", len(surahs))
        return surahs

    async def get_surah(self, surah_id_or_number: int) -> Surah:
        logger.debug("Fetching surah with id/number=%d", surah_id_or_number)
        stmt = select(Surah).where(
            or_(Surah.id == surah_id_or_number, Surah.number == surah_id_or_number)
        )
        result = await self.db.execute(stmt)
        surah = result.scalar_one_or_none()
        if surah is None:
            logger.warning("Surah not found: %d", surah_id_or_number)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Surah {surah_id_or_number} not found",
            )
        return surah

    async def list_verses(
        self,
        surah_id: int | None = None,
        juz_number: int | None = None,
        page_number: int | None = None,
        page: int = 1,
        page_size: int = 20,
        include_features: bool = True,
    ) -> tuple[list[Verse], int]:
        logger.debug(
            "Listing verses filter: surah_id=%s juz_number=%s page_number=%s page=%d page_size=%d",
            surah_id,
            juz_number,
            page_number,
            page,
            page_size,
        )

        base_stmt = select(Verse, func.count().over())
        count_stmt = select(func.count(Verse.id))

        if surah_id is not None:
            base_stmt = base_stmt.where(Verse.surah_id == surah_id)
            count_stmt = count_stmt.where(Verse.surah_id == surah_id)

        if juz_number is not None:
            base_stmt = base_stmt.where(Verse.juz_number == juz_number)
            count_stmt = count_stmt.where(Verse.juz_number == juz_number)

        if page_number is not None:
            base_stmt = base_stmt.where(Verse.page_number == page_number)
            count_stmt = count_stmt.where(Verse.page_number == page_number)

        words = selectinload(Verse.words)
        if not include_features:
            words = words.defer(Word.features_json)
        offset = (page - 1) * page_size
        stmt = (
            base_stmt.options(words, joinedload(Verse.surah))
            .order_by(Verse.surah_id.asc(), Verse.ayah_number.asc())
            .offset(offset)
            .limit(page_size)
        )

        rows = (await self.db.execute(stmt)).all()
        verses = [verse for verse, _ in rows]
        total = rows[0][1] if rows else (await self.db.execute(count_stmt)).scalar_one()

        # Sort words in memory to ensure position order
        for v in verses:
            v.words.sort(key=lambda w: w.position)
            if not include_features:
                for word in v.words:
                    set_committed_value(word, "features_json", None)

        logger.debug("Retrieved %d verses out of %d total", len(verses), total)
        return verses, total

    async def list_juz(self) -> list[JuzSummaryItem]:
        surah_names = {
            number: name
            for number, name in (
                await self.db.execute(select(Surah.number, Surah.name_english))
            ).all()
        }
        fallback_names = {
            cast(int, surah["number"]): cast(str, surah["name_english"])
            for surah in SURAHS_DATA
        }
        names = {**fallback_names, **surah_names}

        positions = (
            await self.db.execute(
                select(Surah.number, Verse.ayah_number).join(
                    Surah, Verse.surah_id == Surah.id
                )
            )
        ).all()
        counts = [0] * len(JUZ_STARTS)
        for surah_number, ayah_number in positions:
            index = bisect_right(JUZ_STARTS, (surah_number, ayah_number)) - 1
            if 0 <= index < len(counts):
                counts[index] += 1

        items: list[JuzSummaryItem] = []
        for index, (surah_number, ayah_number) in enumerate(JUZ_STARTS):
            if index + 1 < len(JUZ_STARTS):
                end_surah, end_ayah = _previous_verse(*JUZ_STARTS[index + 1])
            else:
                end_surah, end_ayah = 114, 6
            items.append(
                JuzSummaryItem(
                    juz_number=index + 1,
                    start_surah_number=surah_number,
                    start_surah_name=names.get(surah_number, ""),
                    start_ayah_number=ayah_number,
                    end_surah_number=end_surah,
                    end_surah_name=names.get(end_surah, ""),
                    end_ayah_number=end_ayah,
                    verse_count=counts[index],
                )
            )
        return items

    async def get_verse(self, verse_id: int) -> Verse:
        logger.debug("Fetching verse id=%d", verse_id)
        stmt = select(Verse).options(selectinload(Verse.words)).where(Verse.id == verse_id)
        result = await self.db.execute(stmt)
        verse = result.scalar_one_or_none()
        if verse is None:
            logger.warning("Verse not found: %d", verse_id)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Verse {verse_id} not found",
            )
        verse.words.sort(key=lambda w: w.position)
        return verse

    async def get_verse_by_surah_ayah(self, surah_number: int, ayah_number: int) -> Verse:
        logger.debug("Fetching verse %d:%d", surah_number, ayah_number)
        stmt = (
            select(Verse)
            .join(Surah, Verse.surah_id == Surah.id)
            .options(selectinload(Verse.words))
            .where(Surah.number == surah_number, Verse.ayah_number == ayah_number)
        )
        result = await self.db.execute(stmt)
        verse = result.scalar_one_or_none()
        if verse is None:
            logger.warning("Verse not found: %d:%d", surah_number, ayah_number)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Verse {surah_number}:{ayah_number} not found",
            )
        verse.words.sort(key=lambda w: w.position)
        return verse

    async def list_roots(
        self,
        min_count: int | None = None,
        pos_tag: str | None = None,
        surah_number: int | None = None,
        limit: int = 50,
    ) -> list[tuple[str, int]]:
        logger.debug(
            "Ranking roots: min_count=%s pos_tag=%s surah_number=%s limit=%d",
            min_count,
            pos_tag,
            surah_number,
            limit,
        )
        stmt = select(Word.root, func.count(Word.id)).where(Word.root.is_not(None))
        if pos_tag is not None:
            stmt = stmt.where(Word.pos_tag == pos_tag)
        if surah_number is not None:
            stmt = stmt.join(Verse, Word.verse_id == Verse.id).join(Surah, Verse.surah_id == Surah.id).where(Surah.number == surah_number)
        stmt = stmt.group_by(Word.root)
        if min_count is not None:
            stmt = stmt.having(func.count(Word.id) >= min_count)
        stmt = stmt.order_by(func.count(Word.id).desc(), Word.root.asc()).limit(limit)
        result = await self.db.execute(stmt)
        rows = [(root, count) for root, count in result.all() if root]
        logger.debug("Found %d roots", len(rows))
        return rows

    async def search(
        self,
        query: str,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[SearchMatchItem], int]:
        clean_q = query.strip()
        if not clean_q:
            return [], 0

        logger.info("Performing Quran search for query=%r page=%d page_size=%d", clean_q, page, page_size)

        if _is_arabic(clean_q):
            field, matches = "text_imlaei", _arabic_match(clean_q)
        elif _is_latin(clean_q):
            field, matches = "translation_en", _text_match(Verse.translation_en, clean_q)
        else:
            field, matches = "translation_ur", _text_match(Verse.translation_ur, clean_q)

        rows = (
            await self.db.execute(
                select(
                    Surah.number,
                    Surah.name_english,
                    Surah.name_transliteration,
                    Verse.ayah_number,
                    Verse.text_uthmani,
                    Verse.translation_en,
                    Verse.translation_ur,
                    func.count().over().label("total"),
                )
                .join(Surah, Verse.surah_id == Surah.id)
                .where(matches)
                .order_by(Surah.number, Verse.ayah_number)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).all()
        if rows:
            total = int(rows[0].total)
        elif page > 1:
            total = (
                await self.db.execute(select(func.count()).select_from(Verse).where(matches))
            ).scalar_one()
        else:
            total = 0
        logger.info("Found %d search matches for query=%r", total, clean_q)
        return [
            SearchMatchItem(
                surah_number=row.number,
                surah_name_english=row.name_english,
                surah_name=row.name_transliteration,
                ayah_number=row.ayah_number,
                text_uthmani=row.text_uthmani,
                translation_en=row.translation_en,
                translation_ur=row.translation_ur,
                matched_field=field,
            )
            for row in rows
        ], total
