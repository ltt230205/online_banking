"""Outbound message adapters (email, SMS).

Only open-source/local infrastructure is used: SMTP goes to Mailpit by default and
SMS is a mock that records a masked in-app notification. Message bodies may contain
an OTP, so neither the body nor the full destination is ever logged or stored.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import make_msgid
import logging
import smtplib
import ssl
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, settings
from app.core.masking import mask_phone
from app.repositories.notification_repository import NotificationRepository


logger = logging.getLogger(__name__)
# Fixed EHLO name: smtplib otherwise calls socket.getfqdn(), which took ~7 s per message on Windows.
EHLO_NAME = "onlinebanking.local"


@dataclass(frozen=True)
class OutboundMessage:
    user_id: int
    destination: str
    subject: str
    body: str
    event_type: str
    # Safe text without secrets, used when a sender must persist a trace.
    summary: str


class MessageSender(Protocol):
    channel: str

    async def send(self, message: OutboundMessage) -> None: ...


class SmtpEmailSender:
    channel = "email"

    def __init__(self, config: Settings = settings) -> None:
        self.config = config

    async def send(self, message: OutboundMessage) -> None:
        await asyncio.to_thread(self.send_sync, message)

    def send_sync(self, message: OutboundMessage) -> None:
        """Blocking SMTP delivery; used directly by the queue worker."""
        self._deliver(message)
        logger.info("Email delivered", extra={"event_type": message.event_type, "target_user_id": message.user_id})

    def _deliver(self, message: OutboundMessage) -> None:
        email = EmailMessage()
        email["From"] = self.config.smtp_from
        email["To"] = message.destination
        email["Subject"] = message.subject
        email["Message-ID"] = make_msgid(domain="onlinebanking.local")
        email.set_content(message.body)
        timeout = self.config.smtp_timeout_seconds
        if self.config.smtp_port == 465:
            client: smtplib.SMTP = smtplib.SMTP_SSL(
                self.config.smtp_host, self.config.smtp_port, timeout=timeout, local_hostname=EHLO_NAME,
                context=ssl.create_default_context(),
            )
        else:
            client = smtplib.SMTP(self.config.smtp_host, self.config.smtp_port, timeout=timeout, local_hostname=EHLO_NAME)
        with client:
            if self.config.smtp_use_tls and self.config.smtp_port != 465:
                client.starttls(context=ssl.create_default_context())
            password = self.config.smtp_password.get_secret_value() if self.config.smtp_password else ""
            if self.config.smtp_username and password:
                client.login(self.config.smtp_username, password)
            client.send_message(email)


class MockSmsSender:
    """Pretends to send an SMS: masked log line + an ``OTP_SMS_MOCK`` notification without the code."""

    channel = "sms"

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def send(self, message: OutboundMessage) -> None:
        masked = mask_phone(message.destination)
        await NotificationRepository(self.session).create_in_app(
            message.user_id, "OTP_SMS_MOCK", "SMS mô phỏng", f"Đã gửi SMS tới {masked}: {message.summary}",
        )
        await self.session.commit()
        logger.info("Mock SMS delivered", extra={"event_type": message.event_type, "destination": masked})


def email_sender() -> MessageSender:
    """Factory kept at module level so tests can replace SMTP with an in-memory sender."""
    return SmtpEmailSender()


def sms_sender(session: AsyncSession) -> MessageSender:
    return MockSmsSender(session)
