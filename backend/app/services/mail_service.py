from __future__ import annotations

import asyncio
import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger("services.mail")

SMTP_TIMEOUT_SECONDS = 20
IMPLICIT_TLS_PORT = 465


class Mailer:
    """Send plain-text email through the SMTP server named in the settings."""

    def __init__(self, settings: Settings):
        self.settings = settings

    @property
    def configured(self) -> bool:
        return bool(self.settings.smtp_host and (self.settings.smtp_from or self.settings.smtp_username))

    async def send(self, to: str, subject: str, body: str) -> None:
        message = EmailMessage()
        message["From"] = self.settings.smtp_from or self.settings.smtp_username
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)
        try:
            await asyncio.to_thread(self._deliver, message)
        except (OSError, smtplib.SMTPException) as exc:
            logger.error("Email could not be sent: %s", type(exc).__name__)

    def _deliver(self, message: EmailMessage) -> None:
        host, port = str(self.settings.smtp_host), self.settings.smtp_port
        context = ssl.create_default_context()
        server: smtplib.SMTP
        if port == IMPLICIT_TLS_PORT:
            server = smtplib.SMTP_SSL(host, port, timeout=SMTP_TIMEOUT_SECONDS, context=context)
        else:
            server = smtplib.SMTP(host, port, timeout=SMTP_TIMEOUT_SECONDS)
        with server:
            if port != IMPLICIT_TLS_PORT:
                server.starttls(context=context)
            if self.settings.smtp_username and self.settings.smtp_password:
                server.login(self.settings.smtp_username, self.settings.smtp_password)
            server.send_message(message)


def get_mailer() -> Mailer:
    return Mailer(get_settings())
