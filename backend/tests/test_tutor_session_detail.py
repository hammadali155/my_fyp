from __future__ import annotations

import pytest
from httpx import AsyncClient

from tests.fake_llm import FakeLLMClient
from tests.test_tutor import _second_user_headers, _use_llm


@pytest.mark.asyncio
async def test_session_detail_returns_ordered_messages(
    client: AsyncClient, auth_headers, seed_quran_data
) -> None:
    _use_llm(FakeLLMClient(reply="See 1:1."))
    created = await client.post(
        "/api/v1/tutor/chat",
        json={"message": "What does 1:1 mean?"},
        headers=auth_headers,
    )
    assert created.status_code == 200
    session_id = created.json()["session_id"]

    response = await client.get(
        f"/api/v1/tutor/sessions/{session_id}", headers=auth_headers
    )

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == session_id
    assert body["message_count"] == 2
    roles = [m["role"] for m in body["messages"]]
    assert roles == ["user", "assistant"]
    assert body["messages"][0]["content"] == "What does 1:1 mean?"
    created_at = [m["created_at"] for m in body["messages"]]
    assert created_at == sorted(created_at)


@pytest.mark.asyncio
async def test_session_detail_other_user_gets_404(
    client: AsyncClient, auth_headers, seed_quran_data
) -> None:
    _use_llm(FakeLLMClient(reply="hi"))
    created = await client.post(
        "/api/v1/tutor/chat",
        json={"message": "hi"},
        headers=auth_headers,
    )
    assert created.status_code == 200
    session_id = created.json()["session_id"]

    other_headers = await _second_user_headers(client)

    response = await client.get(
        f"/api/v1/tutor/sessions/{session_id}", headers=other_headers
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_session_detail_missing_session_404(
    client: AsyncClient, auth_headers
) -> None:
    response = await client.get("/api/v1/tutor/sessions/999999", headers=auth_headers)
    assert response.status_code == 404
