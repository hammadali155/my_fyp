from __future__ import annotations

from httpx import AsyncClient


async def test_juz_index_lists_all_thirty_juz(
    client: AsyncClient, seed_quran_data
) -> None:
    response = await client.get("/api/v1/quran/juz")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 30
    assert [item["juz_number"] for item in body["items"]] == list(range(1, 31))

    first = body["items"][0]
    assert first["start_surah_number"] == 1
    assert first["start_ayah_number"] == 1
    assert first["verse_count"] == 2
