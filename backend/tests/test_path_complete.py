from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.path import Lesson, LessonPrerequisite, QuizAttempt
from app.models.user import User


async def _learner(db: AsyncSession) -> User:
    return (
        await db.execute(select(User).where(User.email == "talib@example.com"))
    ).scalar_one()


async def _lesson(db: AsyncSession, sequence: int, root: str) -> Lesson:
    lesson = Lesson(
        title=f"Root {root}",
        module="vocabulary",
        level="beginner",
        sequence=sequence,
        root=root,
        content_json={"root": root, "forms": [], "example": None},
        est_minutes=10,
    )
    db.add(lesson)
    await db.flush()
    return lesson


async def _seed_chain(db: AsyncSession) -> list[int]:
    roots = ["رحم", "علم", "قول", "كتب", "حمد"]
    lessons = [await _lesson(db, index + 1, root) for index, root in enumerate(roots)]
    for previous, current in zip(lessons, lessons[1:], strict=False):
        db.add(
            LessonPrerequisite(
                lesson_id=current.id, requires_lesson_id=previous.id
            )
        )
    await db.commit()
    return [lesson.id for lesson in lessons]


async def _attempt(db: AsyncSession, lesson_id: int, score: int) -> None:
    db.add(
        QuizAttempt(
            user_id=(await _learner(db)).id,
            lesson_id=lesson_id,
            kind="lesson",
            seed=1,
            questions_json=[],
            answer_key_json=[],
            status="submitted",
            score=score,
            total=5,
        )
    )
    await db.commit()


async def _complete(client, auth_headers, lesson_id: int, db: AsyncSession | None = None):
    if db is not None:
        await _attempt(db, lesson_id, 4)
    return await client.post(
        f"/api/v1/path/lessons/{lesson_id}/complete", headers=auth_headers
    )


async def test_first_completion_awards_xp_and_unlocks_next(
    client, auth_headers, db_session: AsyncSession
) -> None:
    ids = await _seed_chain(db_session)

    response = await _complete(client, auth_headers, ids[0], db_session)
    assert response.status_code == 200
    body = response.json()
    assert body["lesson_id"] == ids[0]
    assert body["status"] == "completed"
    assert body["score"] is None
    assert body["unlocked"] == [ids[1]]
    assert body["xp_awarded"] == 20
    assert body["streak_days"] == 1

    db_session.expire_all()
    user = await _learner(db_session)
    assert user.xp == 20
    assert user.streak_days == 1
    assert user.last_activity_date == datetime.now(UTC).date()

    plan = await client.get("/api/v1/path/plan", headers=auth_headers)
    statuses = {row["id"]: row["status"] for row in plan.json()["lessons"]}
    assert statuses[ids[0]] == "completed"
    assert statuses[ids[1]] == "available"
    assert statuses[ids[2]] == "locked"


async def test_repeating_completion_is_idempotent(
    client, auth_headers, db_session: AsyncSession
) -> None:
    ids = await _seed_chain(db_session)

    first = await _complete(client, auth_headers, ids[0], db_session)
    second = await _complete(client, auth_headers, ids[0], db_session)
    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["xp_awarded"] == 0
    assert second.json()["unlocked"] == []

    db_session.expire_all()
    user = await _learner(db_session)
    assert user.xp == 20


async def test_completing_a_locked_lesson_returns_409(
    client, auth_headers, db_session: AsyncSession
) -> None:
    ids = await _seed_chain(db_session)

    response = await _complete(client, auth_headers, ids[2], db_session)
    assert response.status_code == 409


async def test_streak_counts_one_day_once_and_resets_after_a_gap(
    client, auth_headers, db_session: AsyncSession
) -> None:
    ids = await _seed_chain(db_session)

    for lesson_id in ids[:3]:
        assert (await _complete(client, auth_headers, lesson_id, db_session)).status_code == 200

    db_session.expire_all()
    user = await _learner(db_session)
    assert user.xp == 60
    assert user.streak_days == 1

    user.last_activity_date = datetime.now(UTC).date() - timedelta(days=1)
    user.streak_days = 1
    await db_session.commit()

    response = await _complete(client, auth_headers, ids[3], db_session)
    assert response.status_code == 200
    assert response.json()["streak_days"] == 2

    db_session.expire_all()
    user = await _learner(db_session)
    user.last_activity_date = datetime.now(UTC).date() - timedelta(days=3)
    user.streak_days = 5
    await db_session.commit()

    response = await _complete(client, auth_headers, ids[4], db_session)
    assert response.status_code == 200
    assert response.json()["streak_days"] == 1


async def test_complete_requires_authentication(client, db_session: AsyncSession) -> None:
    ids = await _seed_chain(db_session)
    response = await client.post(f"/api/v1/path/lessons/{ids[0]}/complete")
    assert response.status_code == 401


async def test_completed_lesson_still_reads_its_content(
    client, auth_headers, db_session: AsyncSession
) -> None:
    ids = await _seed_chain(db_session)
    await _complete(client, auth_headers, ids[0], db_session)

    response = await client.get(
        f"/api/v1/path/lessons/{ids[0]}", headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["status"] == "completed"


async def test_completion_records_xp_in_ledger_and_awards_badge(
    client, auth_headers, db_session: AsyncSession
) -> None:
    ids = await _seed_chain(db_session)
    await _complete(client, auth_headers, ids[0], db_session)
    await _complete(client, auth_headers, ids[0], db_session)

    summary = (await client.get("/api/v1/progress/summary", headers=auth_headers)).json()
    assert summary["xp_total"] == summary["xp_weekly"] == 20
    badges = (await client.get("/api/v1/progress/badges", headers=auth_headers)).json()
    earned = {badge["slug"] for badge in badges["items"] if badge["earned"]}
    assert "first_lesson" in earned


async def test_lesson_needs_a_passed_quiz(
    client, auth_headers, db_session: AsyncSession
) -> None:
    ids = await _seed_chain(db_session)
    assert (await _complete(client, auth_headers, ids[0])).status_code == 409
    await _attempt(db_session, ids[0], 3)

    refused = await _complete(client, auth_headers, ids[0])

    assert refused.status_code == 409
    assert "4 of 5" in refused.json()["detail"]
    db_session.expire_all()
    assert (await _learner(db_session)).xp == 0


async def test_completion_names_the_next_lesson(
    client, auth_headers, db_session: AsyncSession
) -> None:
    ids = await _seed_chain(db_session)

    first = (await _complete(client, auth_headers, ids[0], db_session)).json()
    await _complete(client, auth_headers, ids[1], db_session)
    repeated = (await _complete(client, auth_headers, ids[0])).json()

    assert first["next_lesson_id"] == ids[1]
    assert first["level_up"] is False
    assert repeated["next_lesson_id"] == ids[2]


async def test_last_lesson_of_a_level_moves_the_learner_up(
    client, auth_headers, db_session: AsyncSession
) -> None:
    ids = await _seed_chain(db_session)
    upper = await _lesson(db_session, 50, "نور")
    upper.level = "intermediate"
    await db_session.commit()

    for lesson_id in ids:
        body = (await _complete(client, auth_headers, lesson_id, db_session)).json()
        assert body["level_up"] is (lesson_id == ids[-1])

    assert body["level"] == "intermediate"
    assert body["next_lesson_id"] == upper.id
    plan = (await client.get("/api/v1/path/plan", headers=auth_headers)).json()
    assert plan["level"] == "intermediate"


async def test_learner_stays_when_no_higher_lessons_exist(
    client, auth_headers, db_session: AsyncSession
) -> None:
    ids = await _seed_chain(db_session)
    for lesson_id in ids:
        body = (await _complete(client, auth_headers, lesson_id, db_session)).json()

    assert body["level"] == "beginner"
    assert body["level_up"] is False
    assert body["next_lesson_id"] is None


async def test_earlier_level_lesson_leads_to_the_next_one_there(
    client, auth_headers, db_session: AsyncSession
) -> None:
    ids = await _seed_chain(db_session)
    upper = await _lesson(db_session, 50, "نور")
    upper.level = "intermediate"
    (await _learner(db_session)).level = "intermediate"
    await db_session.commit()

    middle = (await _complete(client, auth_headers, ids[2], db_session)).json()
    assert middle["next_lesson_id"] == ids[3]
    assert middle["level"] == "intermediate"
    for lesson_id in (ids[0], ids[1], ids[3]):
        await _complete(client, auth_headers, lesson_id, db_session)
    last = (await _complete(client, auth_headers, ids[4], db_session)).json()

    assert last["level_up"] is False
    assert last["next_lesson_id"] == upper.id
