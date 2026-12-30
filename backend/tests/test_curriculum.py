from __future__ import annotations

import dataclasses

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.curriculum import CONCEPTS, WorkedRef
from app.models.curriculum import Concept, ConceptExample, ConceptExercise, ConceptMastery
from app.models.quran import NahwAnnotation, Surah, Verse, Word
from app.services import curriculum_service
from app.services.curriculum_seed import CurriculumSeedError, seed_curriculum

BASE = "/api/v1/curriculum"
SPECS = tuple(
    dataclasses.replace(spec, worked=[], reviewed_by="Test Teacher") for spec in CONCEPTS[:3]
)


@pytest.fixture
async def corpus(db_session: AsyncSession) -> None:
    """Hand-made sentences, not Quranic text."""
    db_session.add(
        Surah(
            id=112, number=112, name_arabic="اختبار", name_transliteration="Test",
            name_english="Test", revelation_place="Makkah", verse_count=8,
        )
    )
    await db_session.flush()
    nouns = ["وَلَدٌ", "رَجُلٌ", "قَلَمٌ", "بَابٌ", "كِتَابٌ", "نَجْمٌ", "قَمَرٌ", "شَجَرٌ"]
    for index, noun in enumerate(nouns, start=1):
        db_session.add(
            Verse(id=index, surah_id=112, ayah_number=index, text_uthmani=f"كَتَبَ {noun} فِى بَيْتٍ")
        )
        await db_session.flush()
        rows = [
            ("كَتَبَ", "V", "PERF", None),
            (noun, "N", None, "مرفوع"),
            ("فِى", "P", None, None),
            ("بَيْتٍ", "N", None, "مجرور"),
        ]
        for position, (text, tag, tense, irab) in enumerate(rows, start=1):
            word = Word(
                verse_id=index, position=position, text_uthmani=text, lemma=f"{text}{index}",
                pos_tag=tag, tense=tense, features_json={"segments": []},
            )
            db_session.add(word)
            await db_session.flush()
            db_session.add(
                NahwAnnotation(
                    verse_id=index, word_id=word.id, token_index=position, role="root",
                    irab=irab, head_index=-1,
                )
            )
    await db_session.commit()


@pytest.fixture
async def curriculum(db_session: AsyncSession, corpus: None) -> None:
    await seed_curriculum(db_session, SPECS)
    await db_session.commit()


async def _practice(client, headers, slug: str = "word-types") -> list[dict]:
    response = await client.post(f"{BASE}/concepts/{slug}/practice", headers=headers)
    assert response.status_code == 200
    return response.json()["exercises"]


async def _answer(client, headers, db: AsyncSession, exercise: dict, correct: bool = True) -> dict:
    right = (
        await db.execute(
            select(ConceptExercise.correct_option_id).where(ConceptExercise.id == exercise["id"])
        )
    ).scalar_one()
    option = right if correct else next(o["id"] for o in exercise["options"] if o["id"] != right)
    response = await client.post(
        f"{BASE}/exercises/{exercise['id']}/answer", json={"option_id": option}, headers=headers
    )
    assert response.status_code == 200
    return response.json()


async def test_concepts_show_lock_state(client, auth_headers, curriculum) -> None:
    body = (await client.get(f"{BASE}/concepts", headers=auth_headers)).json()
    assert {c["slug"]: c["status"] for c in body["concepts"]} == {
        "word-types": "available", "verb-tenses": "locked", "case-endings": "locked",
    }
    assert body["next_concept"] == "word-types"


async def test_routes_require_login(client, curriculum) -> None:
    for method, path in (
        ("GET", "/concepts"), ("GET", "/concepts/word-types"), ("GET", "/goals/112"),
        ("POST", "/concepts/word-types/practice"), ("POST", "/exercises/1/answer"),
    ):
        assert (await client.request(method, BASE + path)).status_code == 401


async def test_drafts_are_hidden_until_a_teacher_approves(
    client, auth_headers, corpus, db_session, monkeypatch
) -> None:
    drafts = tuple(dataclasses.replace(spec, reviewed_by=None) for spec in SPECS)
    await seed_curriculum(db_session, drafts)
    await db_session.commit()
    body = (await client.get(f"{BASE}/concepts", headers=auth_headers)).json()
    assert body["concepts"] == []
    response = await client.get(f"{BASE}/concepts/word-types", headers=auth_headers)
    assert response.status_code == 404

    monkeypatch.setattr(get_settings(), "curriculum_show_drafts", True)
    body = (await client.get(f"{BASE}/concepts", headers=auth_headers)).json()
    assert [c["review_status"] for c in body["concepts"]] == ["draft"] * 3


async def test_locked_and_unknown_concepts(client, auth_headers, curriculum) -> None:
    for slug, code in (("verb-tenses", 409), ("nothing", 404)):
        assert (await client.get(f"{BASE}/concepts/{slug}", headers=auth_headers)).status_code == code
        response = await client.post(f"{BASE}/concepts/{slug}/practice", headers=auth_headers)
        assert response.status_code == code


async def test_practice_hides_answers_and_reuses_open_exercises(
    client, auth_headers, curriculum
) -> None:
    response = await client.post(f"{BASE}/concepts/word-types/practice", headers=auth_headers)
    assert "correct" not in response.text and "explanation" not in response.text
    first = response.json()["exercises"]
    assert len(first) == 5
    for item in first:
        assert item["highlight_word_id"] in {w["word_id"] for w in item["verse"]["words"]}
    again = await _practice(client, auth_headers)
    assert [e["id"] for e in again] == [e["id"] for e in first]


async def test_mastering_a_concept_unlocks_the_next_and_awards_xp_once(
    client, auth_headers, curriculum, db_session
) -> None:
    results = [
        await _answer(client, auth_headers, db_session, item)
        for item in await _practice(client, auth_headers)
    ]
    assert [r["mastered"] for r in results] == [False] * 4 + [True]
    assert results[-1]["xp_awarded"] == 20
    assert set(results[-1]["unlocked"]) == {"verb-tenses", "case-endings"}

    extra = await _answer(
        client, auth_headers, db_session, (await _practice(client, auth_headers))[0], correct=False
    )
    assert extra["xp_awarded"] == 0
    assert extra["mastered"] is True
    summary = (await client.get("/api/v1/progress/summary", headers=auth_headers)).json()
    assert summary["xp_total"] == summary["xp_weekly"] == 20


async def test_wrong_answer_lowers_mastery_and_explains(
    client, auth_headers, curriculum, db_session
) -> None:
    items = await _practice(client, auth_headers)
    up = await _answer(client, auth_headers, db_session, items[0])
    down = await _answer(client, auth_headers, db_session, items[1], correct=False)
    assert down["mastery"] < up["mastery"]
    assert down["explanation"]


async def test_answer_errors(client, auth_headers, curriculum, db_session) -> None:
    item = (await _practice(client, auth_headers))[0]
    url = f"{BASE}/exercises/{item['id']}/answer"
    bad = await client.post(url, json={"option_id": "zzz"}, headers=auth_headers)
    assert bad.status_code == 422
    await _answer(client, auth_headers, db_session, item)
    twice = await client.post(url, json={"option_id": "ism"}, headers=auth_headers)
    assert twice.status_code == 409

    other = await client.post(
        "/api/v1/auth/register",
        json={"email": "other@example.com", "name": "Other", "password": "SecurePassword123!"},
    )
    headers = {"Authorization": f"Bearer {other.json()['tokens']['access_token']}"}
    foreign = await client.post(url, json={"option_id": "ism"}, headers=headers)
    assert foreign.status_code == 404


async def test_goal_lists_verses_and_progress(client, auth_headers, curriculum) -> None:
    body = (await client.get(f"{BASE}/goals/112", headers=auth_headers)).json()
    assert len(body["verses"]) == 8
    assert body["mastered"] == 0
    assert body["next_concept"] == "word-types"
    for surah, code in ((2, 404), (115, 422)):
        response = await client.get(f"{BASE}/goals/{surah}", headers=auth_headers)
        assert response.status_code == code


async def test_reseeding_keeps_progress(client, auth_headers, curriculum, db_session) -> None:
    await _answer(client, auth_headers, db_session, (await _practice(client, auth_headers))[0])
    before = (await db_session.execute(select(Concept.id).order_by(Concept.id))).scalars().all()
    count = select(func.count()).select_from(ConceptExample)
    examples = (await db_session.execute(count)).scalar_one()
    await seed_curriculum(db_session, SPECS)
    await db_session.commit()
    after = (await db_session.execute(select(Concept.id).order_by(Concept.id))).scalars().all()
    assert after == before
    assert (await db_session.execute(count)).scalar_one() == examples
    assert (
        await db_session.execute(select(func.count()).select_from(ConceptMastery))
    ).scalar_one() == 1


async def test_seeding_rejects_content_that_disagrees_with_the_corpus(db_session, corpus) -> None:
    for ref in (
        WorkedRef(112, 1, 1, {"pos_tag": "N"}, "wrong tag"),
        WorkedRef(112, 99, 1, {}, "missing verse"),
    ):
        with pytest.raises(CurriculumSeedError):
            await seed_curriculum(db_session, (dataclasses.replace(SPECS[0], worked=[ref]),))


def test_known_vocabulary_comes_first() -> None:
    import random

    def example(word_id: int, lemma: str) -> ConceptExample:
        return ConceptExample(
            word_id=word_id, verse_id=word_id, answer="1", option_word_ids=[1, 2, 3],
            lemma_rarity={lemma: 0.9},
        )

    items = [example(i, f"l{i}") for i in range(1, 40)]
    known = {f"l{i}" for i in range(30, 40)}
    chosen = curriculum_service.choose_examples(items, known, set(), 5, random.Random(1))
    assert {item.word_id for item in chosen} <= set(range(30, 40))
