from __future__ import annotations

from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.deck import STARTER_DECK_NAME, Deck
from app.models.quran import Surah, Verse, Word
from app.models.srs import SRSCard
from app.schemas.deck import DeckCreate, DeckDetailResponse, DeckResponse, DeckStateCounts
from app.services.srs_service import SRSService, _card_response

logger = get_logger("services.deck")

STATES = ("new", "learning", "review", "graduated")

STARTER_DECK_SIZE = 50


class DeckService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_decks(self, user_id: int) -> list[DeckResponse]:
        decks = (
            await self.db.execute(
                select(Deck).where(Deck.user_id == user_id).order_by(Deck.created_at.asc())
            )
        ).scalars().all()
        counts = await self._counts_by_deck(user_id, [deck.id for deck in decks])
        return [self._to_response(deck, counts[deck.id]) for deck in decks]

    async def create_deck(self, user_id: int, req: DeckCreate) -> DeckResponse:
        deck = Deck(user_id=user_id, name=req.name.strip(), is_default=False)
        self.db.add(deck)
        await self.db.commit()
        await self.db.refresh(deck)

        from app.services.progress_service import ProgressService

        await ProgressService(self.db).check_and_award_badges(user_id)
        await self.db.commit()
        return self._to_response(deck, DeckStateCounts())

    async def get_deck(self, user_id: int, deck_id: int) -> Deck:
        deck = (
            await self.db.execute(
                select(Deck).where(Deck.id == deck_id, Deck.user_id == user_id)
            )
        ).scalar_one_or_none()
        if deck is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deck not found")
        return deck

    async def get_deck_detail(self, user_id: int, deck_id: int) -> DeckDetailResponse:
        deck = await self.get_deck(user_id, deck_id)
        counts = await self._state_counts(user_id, deck.id)
        cards = list(
            (
                await self.db.execute(
                    select(SRSCard)
                    .where(SRSCard.user_id == user_id, SRSCard.deck_id == deck.id)
                    .order_by(SRSCard.created_at.desc(), SRSCard.id.desc())
                )
            )
            .scalars()
            .all()
        )
        contexts = await SRSService(self.db)._load_contexts(cards)
        base = self._to_response(deck, counts)
        return DeckDetailResponse(
            **base.model_dump(),
            cards=[_card_response(card, contexts.get(card.id)) for card in cards],
        )

    async def add_words(self, user_id: int, deck_id: int, word_ids: list[int]) -> tuple[int, int, list[int]]:
        deck = await self.get_deck(user_id, deck_id)
        existing = set(
            (
                await self.db.execute(
                    select(SRSCard.word_id).where(
                        SRSCard.user_id == user_id,
                        SRSCard.deck_id == deck.id,
                        SRSCard.word_id.in_(word_ids),
                    )
                )
            )
            .scalars()
            .all()
        )
        new_ids = [item for item in dict.fromkeys(word_ids) if item not in existing]
        found = {
            word.id: (word, ayah_number, surah_number)
            for word, ayah_number, surah_number in (
                await self.db.execute(
                    select(Word, Verse.ayah_number, Surah.number)
                    .outerjoin(Verse, Verse.id == Word.verse_id)
                    .outerjoin(Surah, Surah.id == Verse.surah_id)
                    .where(Word.id.in_(new_ids))
                )
            ).all()
        }
        cards: list[SRSCard] = []
        now = datetime.now(UTC)
        for word_id in new_ids:
            if word_id not in found:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Word {word_id} not found")
            word, ayah_number, surah_number = found[word_id]
            cards.append(
                SRSCard(
                    user_id=user_id,
                    word_id=word.id,
                    deck_id=deck.id,
                    item_type="vocabulary",
                    front=word.text_uthmani,
                    back=word.translation_en or "",
                    hint=word.root,
                    surah_number=surah_number,
                    ayah_number=ayah_number,
                    due_date=now,
                )
            )
        self.db.add_all(cards)
        await self.db.flush()
        card_ids = [card.id for card in cards]
        added = len(cards)
        skipped = len(word_ids) - added
        await self.db.commit()
        return added, skipped, card_ids

    async def ensure_starter_deck(self, user_id: int, *, size: int = STARTER_DECK_SIZE) -> DeckResponse:
        deck = (
            await self.db.execute(
                select(Deck).where(Deck.user_id == user_id, Deck.name == STARTER_DECK_NAME)
            )
        ).scalar_one_or_none()
        if deck is None:
            deck = Deck(user_id=user_id, name=STARTER_DECK_NAME, is_default=False)
            self.db.add(deck)
            await self.db.commit()
            await self.db.refresh(deck)

        from app.services.frequency_service import FrequencyService

        roots = await FrequencyService(self.db).root_frequencies(limit=size)
        glossed = case((func.coalesce(Word.translation_en, "") != "", Word.id))
        first_words = {
            root: glossed_id or any_id
            for root, glossed_id, any_id in (
                await self.db.execute(
                    select(Word.root, func.min(glossed), func.min(Word.id))
                    .where(Word.root.in_([root for root, _count in roots]))
                    .group_by(Word.root)
                )
            ).all()
        }
        word_ids = [first_words[root] for root, _count in roots if root in first_words]

        if word_ids:
            await self.add_words(user_id=user_id, deck_id=deck.id, word_ids=word_ids)

        counts = await self._state_counts(user_id, deck.id)
        return self._to_response(deck, counts)

    async def delete_deck(self, user_id: int, deck_id: int) -> None:
        deck = await self.get_deck(user_id, deck_id)
        await self.db.delete(deck)
        await self.db.commit()

    async def _state_counts(self, user_id: int, deck_id: int) -> DeckStateCounts:
        return (await self._counts_by_deck(user_id, [deck_id]))[deck_id]

    async def _counts_by_deck(
        self, user_id: int, deck_ids: list[int]
    ) -> dict[int, DeckStateCounts]:
        counts = {deck_id: DeckStateCounts() for deck_id in deck_ids}
        rows = (
            await self.db.execute(
                select(SRSCard.deck_id, SRSCard.state, func.count(SRSCard.id))
                .where(SRSCard.user_id == user_id, SRSCard.deck_id.in_(deck_ids))
                .group_by(SRSCard.deck_id, SRSCard.state)
            )
        ).all()
        for deck_id, state, count in rows:
            if deck_id is not None and state in STATES:
                setattr(counts[deck_id], state, count)
        return counts

    def _to_response(self, deck: Deck, counts: DeckStateCounts) -> DeckResponse:
        total = counts.new + counts.learning + counts.review + counts.graduated
        return DeckResponse(
            id=deck.id,
            name=deck.name,
            is_default=deck.is_default,
            created_at=deck.created_at,
            updated_at=deck.updated_at,
            counts=counts,
            total_cards=total,
        )
