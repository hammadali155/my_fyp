from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.path import Lesson
from app.models.user import User
from app.services.lesson_seed import seed_lessons
from app.services.quiz_service import QuizService


@pytest.fixture
async def lessons(db_session: AsyncSession, seed_quiz_data: None) -> None:
    await seed_lessons(
        db_session,
        bands={"beginner": (1, 4), "intermediate": (5, 9), "advanced": (10, 30)},
        min_occurrences=1,
    )
    await db_session.commit()


async def _answers(db: AsyncSession, correct_count: int) -> list[dict[str, str | int]]:
    questions, key = await QuizService(db).build_assessment()
    answers: list[dict[str, str | int]] = []
    for position, item in enumerate(key):
        correct = item["correct_option_id"]
        if position < correct_count:
            chosen = correct
        else:
            chosen = next(
                option.id
                for option in questions[item["index"] - 1].options
                if option.id != correct
            )
        answers.append({"index": item["index"], "option_id": chosen})
    return answers


async def test_assessment_returns_twenty_questions(
    client, auth_headers, lessons: None
) -> None:
    response = await client.get("/api/v1/path/assess", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 20
    assert len(body["questions"]) == 20
    counts: dict[str, int] = {}
    for question in body["questions"]:
        counts[question["type"]] = counts.get(question["type"], 0) + 1
        assert len({option["text"] for option in question["options"]}) == 4
    assert set(counts) == {"meaning", "word", "fill_blank", "root_family"}
    assert "correct_option_id" not in response.text


async def test_assessment_is_deterministic(
    client, auth_headers, lessons: None
) -> None:
    first = await client.get("/api/v1/path/assess", headers=auth_headers)
    second = await client.get("/api/v1/path/assess", headers=auth_headers)
    assert first.json() == second.json()


async def test_all_correct_places_advanced(
    client, auth_headers, db_session: AsyncSession, lessons: None
) -> None:
    answers = await _answers(db_session, correct_count=20)
    response = await client.post(
        "/api/v1/path/assess",
        json={"answers": answers},
        headers=auth_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["score"] == 20
    assert body["total"] == 20
    assert body["placed_level"] == "advanced"
    assert body["previous_level"] == "beginner"

    db_session.expire_all()
    user = (await db_session.execute(select(User))).scalars().one()
    assert user.level == "advanced"


async def test_twelve_correct_places_intermediate(
    client, auth_headers, db_session: AsyncSession, lessons: None
) -> None:
    answers = await _answers(db_session, correct_count=12)
    response = await client.post(
        "/api/v1/path/assess",
        json={"answers": answers},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["score"] == 12
    assert response.json()["placed_level"] == "intermediate"


async def test_all_wrong_places_beginner(
    client, auth_headers, db_session: AsyncSession, lessons: None
) -> None:
    answers = await _answers(db_session, correct_count=0)
    response = await client.post(
        "/api/v1/path/assess",
        json={"answers": answers},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["score"] == 0
    assert response.json()["placed_level"] == "beginner"


async def test_assessment_requires_authentication(client) -> None:
    assert (await client.get("/api/v1/path/assess")).status_code == 401
    assert (
        await client.post("/api/v1/path/assess", json={"answers": []})
    ).status_code == 401


async def test_questions_climb_from_common_words_to_rare_ones(
    db_session: AsyncSession, lessons: None
) -> None:
    _, key = await QuizService(db_session).build_assessment()
    level_of = {
        word["word_id"]: lesson.level
        for lesson in (await db_session.execute(select(Lesson))).scalars()
        for shown in lesson.content_json["words"]
        for word in (shown, *shown["examples"])
    }
    order = ["beginner", "intermediate", "advanced"]
    levels = [order.index(level_of[item["word_id"]]) for item in key]

    assert levels == sorted(levels)
    assert [levels.count(i) for i in range(3)] == [8, 7, 5]
    assert len({(item["item_type"], item["word_id"]) for item in key}) == 20


async def test_result_explains_answers_and_scores_each_skill(
    client, auth_headers, db_session: AsyncSession, lessons: None
) -> None:
    body = (
        await client.post(
            "/api/v1/path/assess",
            json={"answers": await _answers(db_session, correct_count=12)},
            headers=auth_headers,
        )
    ).json()

    assert sum(skill["correct"] for skill in body["skills"]) == 12
    assert sum(skill["total"] for skill in body["skills"]) == 20
    assert len(body["results"]) == 20
    assert all(item["explanation"] for item in body["results"])


async def test_retake_never_moves_a_learner_down(
    client, auth_headers, db_session: AsyncSession, lessons: None
) -> None:
    for count, level in ((20, "advanced"), (0, "advanced")):
        body = (
            await client.post(
                "/api/v1/path/assess",
                json={"answers": await _answers(db_session, correct_count=count)},
                headers=auth_headers,
            )
        ).json()
        assert body["placed_level"] == level


async def test_assessment_without_lessons_is_refused(
    client, auth_headers, seed_quiz_data: None
) -> None:
    response = await client.get("/api/v1/path/assess", headers=auth_headers)
    assert response.status_code == 409
