from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.main import app
from app.models.user import PasswordReset
from app.services.mail_service import Mailer, get_mailer

EMAIL = "talib@example.com"
NEW = "BrandNewPass456!"
FORGOT = "/api/v1/auth/forgot-password"
RESET = "/api/v1/auth/reset-password"


class FakeMailer:
    def __init__(self, configured: bool = True) -> None:
        self.configured = configured
        self.sent: list[tuple[str, str, str]] = []

    async def send(self, to: str, subject: str, body: str) -> None:
        self.sent.append((to, subject, body))

    @property
    def code(self) -> str:
        found = re.search(r"\b\d{6}\b", self.sent[-1][2])
        assert found is not None
        return found.group()


@pytest.fixture
def mailer(client: AsyncClient):
    fake = FakeMailer()
    app.dependency_overrides[get_mailer] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_mailer, None)


async def _reset(client: AsyncClient, code: str, password: str = NEW):
    return await client.post(
        RESET, json={"email": EMAIL, "code": code, "new_password": password}
    )


async def _login(client: AsyncClient, password: str) -> int:
    response = await client.post(
        "/api/v1/auth/login", json={"email": EMAIL, "password": password}
    )
    return response.status_code


async def _make_older(db: AsyncSession, minutes: int) -> None:
    await db.execute(
        update(PasswordReset).values(
            created_at=datetime.now(UTC) - timedelta(minutes=minutes)
        )
    )
    await db.commit()


async def test_emailed_code_sets_a_new_password(client, registered_user, mailer) -> None:
    response = await client.post(FORGOT, json={"email": EMAIL.upper()})
    assert response.status_code == 202
    assert mailer.sent[0][0] == EMAIL
    assert mailer.code not in response.text

    assert (await _reset(client, mailer.code)).status_code == 200

    assert await _login(client, NEW) == 200
    assert await _login(client, "SecurePassword123!") == 401


async def test_reset_signs_out_other_devices(client, registered_user, mailer) -> None:
    await client.post(FORGOT, json={"email": EMAIL})
    await _reset(client, mailer.code)

    response = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": registered_user["tokens"]["refresh_token"]},
    )
    assert response.status_code == 401


async def test_unknown_email_gets_the_same_answer(client, registered_user, mailer) -> None:
    known = await client.post(FORGOT, json={"email": EMAIL})
    unknown = await client.post(FORGOT, json={"email": "nobody@example.com"})

    assert (unknown.status_code, unknown.json()) == (known.status_code, known.json())
    assert len(mailer.sent) == 1


async def test_code_works_once(client, registered_user, mailer) -> None:
    await client.post(FORGOT, json={"email": EMAIL})
    await _reset(client, mailer.code)

    assert (await _reset(client, mailer.code, "AnotherPass789!")).status_code == 400
    assert await _login(client, NEW) == 200


async def test_five_wrong_tries_lock_the_code(client, registered_user, mailer) -> None:
    await client.post(FORGOT, json={"email": EMAIL})
    wrong = "000000" if mailer.code != "000000" else "111111"
    for _ in range(5):
        assert (await _reset(client, wrong)).status_code == 400

    assert (await _reset(client, mailer.code)).status_code == 400
    assert await _login(client, "SecurePassword123!") == 200


async def test_expired_code_is_refused(
    client, registered_user, mailer, db_session: AsyncSession
) -> None:
    await client.post(FORGOT, json={"email": EMAIL})
    await db_session.execute(
        update(PasswordReset).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )
    await db_session.commit()

    assert (await _reset(client, mailer.code)).status_code == 400


async def test_new_code_replaces_the_old_one(
    client, registered_user, mailer, db_session: AsyncSession
) -> None:
    await client.post(FORGOT, json={"email": EMAIL})
    first = mailer.code
    await client.post(FORGOT, json={"email": EMAIL})
    assert len(mailer.sent) == 1, "asking twice within a minute sends one email"

    await _make_older(db_session, 2)
    await client.post(FORGOT, json={"email": EMAIL})
    assert len(mailer.sent) == 2
    if first != mailer.code:
        assert (await _reset(client, first)).status_code == 400
    assert (await _reset(client, mailer.code)).status_code == 200


async def test_codes_per_day_are_limited(
    client, registered_user, mailer, db_session: AsyncSession
) -> None:
    for _ in range(7):
        await client.post(FORGOT, json={"email": EMAIL})
        await _make_older(db_session, 2)
    assert len(mailer.sent) == 5


async def test_code_is_not_stored_as_text(
    client, registered_user, mailer, db_session: AsyncSession
) -> None:
    await client.post(FORGOT, json={"email": EMAIL})
    stored = (await db_session.execute(select(PasswordReset))).scalar_one()
    assert mailer.code not in stored.code_hash


async def test_reset_says_so_when_email_is_not_set_up(client, registered_user) -> None:
    app.dependency_overrides[get_mailer] = lambda: FakeMailer(configured=False)
    try:
        response = await client.post(FORGOT, json={"email": EMAIL})
    finally:
        app.dependency_overrides.pop(get_mailer, None)
    assert response.status_code == 503


async def test_short_password_is_refused(client, registered_user, mailer) -> None:
    await client.post(FORGOT, json={"email": EMAIL})
    assert (await _reset(client, mailer.code, "short")).status_code == 422


@pytest.mark.parametrize(("port", "encrypt_first"), [(587, True), (465, False)])
async def test_mail_is_encrypted_before_the_password_is_sent(
    monkeypatch, port: int, encrypt_first: bool
) -> None:
    steps: list[str] = []

    class FakeServer:
        def __init__(self, *_args, **_kwargs) -> None:
            steps.append("connect")

        def __enter__(self):
            return self

        def __exit__(self, *_args) -> None:
            steps.append("quit")

        def starttls(self, **_kwargs) -> None:
            steps.append("starttls")

        def login(self, *_args) -> None:
            steps.append("login")

        def send_message(self, message) -> None:
            steps.append(f"send {message['To']}")

    kind = "SMTP" if encrypt_first else "SMTP_SSL"
    monkeypatch.setattr(f"app.services.mail_service.smtplib.{kind}", FakeServer)
    settings = Settings(
        smtp_host="mail.example.com", smtp_port=port, smtp_username="a@b.c", smtp_password="x"
    )

    await Mailer(settings).send("talib@example.com", "Hi", "Body")

    tls = ["starttls"] if encrypt_first else []
    assert steps == ["connect", *tls, "login", "send talib@example.com", "quit"]


async def test_mail_failure_does_not_crash(monkeypatch) -> None:
    def refuse(*_args, **_kwargs):
        raise OSError("blocked")

    monkeypatch.setattr("app.services.mail_service.smtplib.SMTP", refuse)
    await Mailer(Settings(smtp_host="h", smtp_from="a@b.c")).send("x@y.z", "s", "b")
