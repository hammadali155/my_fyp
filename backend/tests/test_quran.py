from __future__ import annotations

import pytest
from httpx import AsyncClient

from tests.test_query_counts import count_queries


@pytest.mark.asyncio
async def test_list_surahs(client: AsyncClient, seed_quran_data):
    response = await client.get("/api/v1/quran/surahs")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert len(data["items"]) == 1
    surah = data["items"][0]
    assert surah["number"] == 1
    assert surah["name_arabic"] == "الفاتحة"
    assert surah["name_english"] == "The Opener"


@pytest.mark.asyncio
async def test_get_surah_detail(client: AsyncClient, seed_quran_data):
    response = await client.get("/api/v1/quran/surahs/1")
    assert response.status_code == 200
    surah = response.json()
    assert surah["number"] == 1
    assert surah["verse_count"] == 7


@pytest.mark.asyncio
async def test_get_surah_not_found(client: AsyncClient):
    response = await client.get("/api/v1/quran/surahs/999")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"]


@pytest.mark.asyncio
async def test_list_verses_with_surah_filter(client: AsyncClient, seed_quran_data):
    response = await client.get("/api/v1/quran/verses?surah_id=1&page=1&page_size=10")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert len(data["items"]) == 2
    verse = data["items"][0]
    assert verse["ayah_number"] == 1
    assert "بِسْمِ" in verse["text_uthmani"]
    assert len(verse["words"]) == 4
    assert verse["words"][0]["text_uthmani"] == "بِسْمِ"
    assert verse["words"][0]["root"] == "سمو"


@pytest.mark.asyncio
async def test_get_single_verse_with_words(client: AsyncClient, seed_quran_data):
    response = await client.get("/api/v1/quran/verses/1")
    assert response.status_code == 200
    verse = response.json()
    assert verse["id"] == 1
    assert verse["ayah_number"] == 1
    assert len(verse["words"]) == 4
    assert verse["words"][1]["text_uthmani"] == "ٱللَّهِ"


@pytest.mark.asyncio
async def test_search_quran_arabic(client: AsyncClient, seed_quran_data):
    response = await client.get("/api/v1/quran/search?q=الرحمن")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1
    assert data["items"][0]["surah_number"] == 1


@pytest.mark.asyncio
async def test_search_quran_english(client: AsyncClient, seed_quran_data):
    response = await client.get("/api/v1/quran/search?q=Merciful")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1
    assert data["items"][0]["ayah_number"] == 1


@pytest.mark.asyncio
async def test_word_response_includes_optional_morphology_fields(client: AsyncClient, seed_quran_data):
    response = await client.get("/api/v1/quran/verses/1")
    assert response.status_code == 200
    word = response.json()["words"][0]
    for field in ("pattern", "tense", "voice", "gender", "number", "person", "features_json"):
        assert field in word
        assert word[field] is None


@pytest.mark.asyncio
async def test_get_verse_by_surah_and_ayah(client: AsyncClient, seed_quran_data):
    response = await client.get("/api/v1/quran/surahs/1/verses/1")
    assert response.status_code == 200
    verse = response.json()
    assert verse["ayah_number"] == 1
    assert len(verse["words"]) == 4
    word = verse["words"][0]
    for field in ("pattern", "tense", "voice", "gender", "number", "person", "features_json"):
        assert field in word


@pytest.mark.asyncio
async def test_get_verse_by_surah_and_ayah_not_found(client: AsyncClient, seed_quran_data):
    response = await client.get("/api/v1/quran/surahs/1/verses/99")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_list_verses_filter_by_juz_and_page_number(client: AsyncClient, seed_quran_data):
    response = await client.get("/api/v1/quran/verses?juz_number=1&page_number=1")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    response = await client.get("/api/v1/quran/verses?juz_number=30")
    assert response.json()["total"] == 0
    response = await client.get("/api/v1/quran/verses?page_number=2")
    assert response.json()["total"] == 0


@pytest.mark.asyncio
async def test_search_ignores_arabic_diacritics_and_reports_field(client: AsyncClient, seed_quran_data):
    response = await client.get("/api/v1/quran/search?q=الرَّحْمَٰنِ")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1
    assert data["items"][0]["matched_field"] == "text_imlaei"


@pytest.mark.asyncio
async def test_search_english_matches_translation_and_reports_field(client: AsyncClient, seed_quran_data):
    response = await client.get("/api/v1/quran/search?q=praise")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1
    for item in data["items"]:
        assert item["matched_field"] == "translation_en"


@pytest.mark.asyncio
async def test_search_pagination_max_50(client: AsyncClient, seed_quran_data):
    response = await client.get("/api/v1/quran/search?q=Allah&page_size=51")
    assert response.status_code == 422
    response = await client.get("/api/v1/quran/search?q=Allah&page=1&page_size=1")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_list_roots_ranked_with_filters(client: AsyncClient, seed_quran_data):
    response = await client.get("/api/v1/quran/roots")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 2
    counts = [i["occurrence_count"] for i in data["items"]]
    assert counts == sorted(counts, reverse=True)
    roots = {i["root"]: i["occurrence_count"] for i in data["items"]}
    assert roots["رحم"] == 2
    assert roots["سمو"] == 1

    response = await client.get("/api/v1/quran/roots?min_count=2")
    assert response.json()["total"] == 1

    response = await client.get("/api/v1/quran/roots?pos_tag=PN")
    assert all(i["root"] == "اله" for i in response.json()["items"])

    response = await client.get("/api/v1/quran/roots?surah_number=1&min_count=2")
    assert response.json()["total"] == 1

    response = await client.get("/api/v1/quran/roots?limit=501")
    assert response.status_code == 422

    response = await client.get("/api/v1/quran/roots?limit=1")
    assert response.json()["total"] == 1


@pytest.mark.asyncio
async def test_nahw_verse_annotations(client: AsyncClient, seed_quran_data, db_session):
    from app.models.quran import NahwAnnotation

    db_session.add(NahwAnnotation(verse_id=1, word_id=1, token_index=1, role="فاعل", dep_type="nsubj", head_index=-1, irab="مرفوع", sentence_index=1))
    db_session.add(NahwAnnotation(verse_id=1, word_id=2, token_index=2, role="مفعول به", dep_type="dobj", head_index=1, irab="منصوب", sentence_index=1))
    await db_session.commit()

    response = await client.get("/api/v1/nahw/verse/1/1")
    assert response.status_code == 200
    data = response.json()
    assert data["surah_number"] == 1
    assert data["ayah_number"] == 1
    assert len(data["tokens"]) == 2
    first = data["tokens"][0]
    assert first["role_ar"] == "فاعل"
    assert first["role_key"] == "subject"
    assert first["role_en"] == "Subject"
    assert first["dep_type"] == "nsubj"
    assert first["irab"] == "مرفوع"
    assert first["head_index"] == -1
    assert first["sentence_index"] == 1
    assert first["text_uthmani"] == "بِسْمِ"
    # second token depends on the first
    assert data["tokens"][1]["role_key"] == "object"
    assert data["tokens"][1]["head_index"] == 1


@pytest.mark.asyncio
async def test_nahw_verse_no_annotations_404(client: AsyncClient, seed_quran_data):
    response = await client.get("/api/v1/nahw/verse/1/2")
    assert response.status_code == 200
    data = response.json()
    assert data["tokens"] == []
    assert data["has_annotations"] is False
    assert "No treebank data" in data["message"]


async def test_verses_can_be_listed_without_word_features(
    client: AsyncClient, seed_quran_data, db_session
):
    url = "/api/v1/quran/verses?surah_id=1"
    full = (await client.get(url)).json()
    with count_queries(db_session) as statements:
        small = (await client.get(f"{url}&include_features=false")).json()

    assert all(w["features_json"] is None for v in small["items"] for w in v["words"])
    for verse in full["items"]:
        for word in verse["words"]:
            word["features_json"] = None
    assert small == full
    assert small["surah"]["number"] == 1
    assert len(statements) <= 2
    assert not any("features_json" in statement for statement in statements)


async def test_page_past_the_end_keeps_the_total(client: AsyncClient, seed_quran_data):
    body = (await client.get("/api/v1/quran/verses?surah_id=1&page=9")).json()

    assert body["items"] == []
    assert body["total"] == 2


@pytest.mark.parametrize("q", ["الرَّحْمَٰنِ", "الرحمن", "الحمد لله", "الله"])
async def test_arabic_search_reads_only_the_page_it_shows(
    client: AsyncClient, seed_quran_data, db_session, q: str
):
    with count_queries(db_session) as statements:
        body = (await client.get("/api/v1/quran/search", params={"q": q, "page_size": 1})).json()

    assert body["total"] >= 1
    assert len(body["items"]) == 1
    assert body["items"][0]["matched_field"] == "text_imlaei"
    assert len(statements) == 1
    assert "LIMIT" in statements[0]


async def test_search_treats_wildcards_as_text(client: AsyncClient, seed_quran_data):
    for q in ("%%", "__"):
        body = (await client.get("/api/v1/quran/search", params={"q": q})).json()
        assert body["total"] == 0


async def test_search_page_past_the_end_keeps_the_total(client: AsyncClient, seed_quran_data):
    body = (await client.get("/api/v1/quran/search?q=praise&page=5")).json()
    assert body["items"] == []
    assert body["total"] == 1
