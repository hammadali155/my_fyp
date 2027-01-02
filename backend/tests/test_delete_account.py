from __future__ import annotations

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base
from app.models.chat import ChatMessage, ChatSession
from app.models.path import Lesson, QuizAnswer, QuizAttempt
from app.models.user import User

URL = "/api/v1/auth/delete-account"
PASSWORD = {"password": "SecurePassword123!"}


async def _counts(db: AsyncSession) -> dict[str, int]:
    return {
        table.name: (await db.execute(select(func.count()).select_from(table))).scalar_one()
        for table in Base.metadata.sorted_tables
    }


async def _use_the_app(client: AsyncClient, db: AsyncSession, headers: dict, user_id: int) -> None:
    await client.post("/api/v1/decks/starter", headers=headers)
    cards = (await client.get("/api/v1/srs/due", headers=headers)).json()["cards"]
    assert cards
    await client.post(
        "/api/v1/srs/review", headers=headers, json={"card_id": cards[0]["id"], "rating": 3}
    )
    await client.post("/api/v1/bookmarks", headers=headers, json={"verse_id": 1})
    lesson = (await db.execute(select(Lesson))).scalar_one()
    attempt = QuizAttempt(
        user_id=user_id, lesson_id=lesson.id, kind="lesson", seed=1,
        questions_json=[], answer_key_json=[], total=1,
    )
    chat = ChatSession(user_id=user_id)
    db.add_all([attempt, chat])
    await db.flush()
    db.add(QuizAnswer(attempt_id=attempt.id, question_index=1, option_id="x", is_correct=True))
    db.add(ChatMessage(session_id=chat.id, role="user", content="hello"))
    await db.commit()


async def _second_user(client: AsyncClient) -> dict:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": "other@example.com", "name": "Other", "password": "SecurePassword123!"},
    )
    return response.json()


async def test_account_and_everything_it_owns_is_erased(
    client, auth_headers, registered_user, db_session: AsyncSession, seed_quiz_data
) -> None:
    db_session.add(
        Lesson(
            title="Root", module="vocabulary", level="beginner", sequence=1,
            root="كتب", content_json={}, est_minutes=10,
        )
    )
    await db_session.commit()
    other = await _second_user(client)
    other_headers = {"Authorization": f"Bearer {other['tokens']['access_token']}"}
    await _use_the_app(client, db_session, other_headers, other["user"]["id"])
    expected = await _counts(db_session)
    user_id = registered_user["user"]["id"]
    await _use_the_app(client, db_session, auth_headers, user_id)
    assert (await _counts(db_session))["chat_messages"] == 2

    response = await client.post(URL, headers=auth_headers, json=PASSWORD)

    assert response.status_code == 200
    left = await _counts(db_session)
    expected["users"] -= 1
    expected["refresh_tokens"] -= 1
    assert left == expected
    assert (await db_session.execute(select(User.email))).scalars().all() == ["other@example.com"]
    assert (await client.get("/api/v1/auth/me", headers=auth_headers)).status_code == 401
    assert (await client.get("/api/v1/auth/me", headers=other_headers)).status_code == 200


async def test_wrong_password_deletes_nothing(
    client, auth_headers, db_session: AsyncSession
) -> None:
    response = await client.post(URL, headers=auth_headers, json={"password": "wrong-password"})

    assert response.status_code == 403
    assert (await _counts(db_session))["users"] == 1


async def test_admin_account_is_kept(client, auth_headers, db_session: AsyncSession) -> None:
    (await db_session.execute(select(User))).scalar_one().role = "admin"
    await db_session.commit()

    response = await client.post(URL, headers=auth_headers, json=PASSWORD)

    assert response.status_code == 403
    assert (await _counts(db_session))["users"] == 1


async def test_delete_needs_a_login(client) -> None:
    assert (await client.post(URL, json=PASSWORD)).status_code == 401
