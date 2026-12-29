from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bookmark import Bookmark
from app.models.deck import Deck
from app.models.quran import Verse, Word
from app.services.bookmark_service import BookmarkService
from app.services.deck_service import DeckService


@contextmanager
def count_queries(db: AsyncSession) -> Iterator[list[str]]:
    engine = db.get_bind()
    statements: list[str] = []

    def record(_conn, _cursor, statement, *_args) -> None:
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", record)


async def test_listing_bookmarks_uses_one_query(
    db_session: AsyncSession, registered_user: dict, seed_quran_data
) -> None:
    user_id = int(registered_user["user"]["id"])
    verse_ids = (await db_session.execute(select(Verse.id).limit(3))).scalars().all()
    db_session.add_all([Bookmark(user_id=user_id, verse_id=item) for item in verse_ids])
    await db_session.commit()
    with count_queries(db_session) as statements:
        items = await BookmarkService(db_session).list(user_id)
    assert len(items) == len(verse_ids) > 1
    assert all(item.text_uthmani and item.surah_number for item in items)
    assert len(statements) == 1


async def test_listing_decks_uses_a_fixed_number_of_queries(
    db_session: AsyncSession, registered_user: dict, seed_quran_data
) -> None:
    user_id = int(registered_user["user"]["id"])
    decks = [Deck(user_id=user_id, name=f"Deck {index}") for index in range(4)]
    db_session.add_all(decks)
    await db_session.commit()
    word_id = (await db_session.execute(select(Word.id).limit(1))).scalar_one()
    await DeckService(db_session).add_words(user_id, decks[2].id, [word_id])
    with count_queries(db_session) as statements:
        listed = await DeckService(db_session).list_decks(user_id)
    assert {deck.name: deck.total_cards for deck in listed} == {
        "Deck 0": 0, "Deck 1": 0, "Deck 2": 1, "Deck 3": 0,
    }
    assert len(statements) <= 2


async def test_adding_words_does_not_query_per_word(
    db_session: AsyncSession, registered_user: dict, seed_quran_data
) -> None:
    user_id = int(registered_user["user"]["id"])
    deck = Deck(user_id=user_id, name="Bulk")
    db_session.add(deck)
    await db_session.commit()
    word_ids = list((await db_session.execute(select(Word.id).limit(4))).scalars().all())
    with count_queries(db_session) as statements:
        added, skipped, card_ids = await DeckService(db_session).add_words(
            user_id, deck.id, [*word_ids, word_ids[0]]
        )
    assert (added, skipped, len(card_ids)) == (4, 1, 4)
    assert sum(1 for item in statements if item.lstrip().startswith("SELECT")) <= 3
