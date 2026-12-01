from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.services.deck_service import STARTER_DECK_NAME, STARTER_DECK_SIZE


@pytest.mark.asyncio
async def test_starter_deck_creates_corpus_cards(
    client: AsyncClient, auth_headers, seed_quran_data
) -> None:
    response = await client.post("/api/v1/decks/starter", headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == STARTER_DECK_NAME
    assert body["total_cards"] >= 1
    assert body["counts"]["new"] == body["total_cards"]

    detail = await client.get(f"/api/v1/decks/{body['id']}", headers=auth_headers)
    assert detail.status_code == 200
    cards = detail.json()["cards"]
    assert len(cards) == body["total_cards"]
    for card in cards:
        assert card["front"]
        assert card["word_id"] is not None
        assert card["item_type"] == "vocabulary"


@pytest.mark.asyncio
async def test_starter_deck_is_idempotent(
    client: AsyncClient, auth_headers, seed_quran_data
) -> None:
    first = await client.post("/api/v1/decks/starter", headers=auth_headers)
    second = await client.post("/api/v1/decks/starter", headers=auth_headers)

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]
    assert second.json()["total_cards"] == first.json()["total_cards"]

    listed = await client.get("/api/v1/decks", headers=auth_headers)
    starter = [d for d in listed.json()["items"] if d["name"] == STARTER_DECK_NAME]
    assert len(starter) == 1


@pytest.mark.asyncio
async def test_starter_deck_requires_auth(client: AsyncClient) -> None:
    response = await client.post("/api/v1/decks/starter")
    assert response.status_code == 401


def test_starter_deck_size_constant() -> None:
    assert STARTER_DECK_SIZE == 50
