import asyncio
from dataclasses import asdict
from datetime import UTC, datetime
from decimal import Decimal
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core import queue
from app.core.exceptions import not_found
from app.repositories.notification_repository import NotificationRepository
from app.repositories.rows import NotificationRow
from app.worker import tasks
from app.services import message_sender
from app.services.audit_service import add_audit
from app.services.message_sender import MessageSender, OutboundMessage


logger = logging.getLogger(__name__)

OTP_SUBJECTS = {
    "TRANSFER": "Mã OTP xác nhận chuyển khoản",
    "BILL_PAYMENT": "Mã OTP xác nhận thanh toán hóa đơn",
    "LOGIN_2FA": "Mã OTP đăng nhập",
    "PASSWORD_RESET": "Mã đặt lại mật khẩu",
}


def format_vnd(amount: Decimal) -> str:
    return f"{amount:,.0f}".replace(",", ".")


class NotificationService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.notifications = NotificationRepository(session)

    async def create_in_app(self, user_id: int, event_type: str, title: str, content: str) -> None:
        await self.notifications.create_in_app(user_id, event_type, title, content)

    # Outbound delivery. Call only AFTER the business transaction has committed:
    # these methods may commit an audit row and they never raise.

    async def send_otp(self, *, user_id: int, email: str, phone: str | None, purpose: str, code: str, reference: str) -> None:
        subject = OTP_SUBJECTS.get(purpose, "Mã OTP")
        body = (
            f"Mã OTP của bạn là {code} cho {reference}. Mã có hiệu lực 5 phút và chỉ dùng một lần.\n"
            "Không chia sẻ mã này với bất kỳ ai, kể cả nhân viên ngân hàng."
        )
        summary = f"{subject} cho {reference}"
        channel = settings.otp_channel
        if channel in ("email", "both") or not phone:
            await self._deliver(
                message_sender.email_sender(),
                OutboundMessage(user_id, email, subject, body, f"OTP_{purpose}", summary),
            )
        if channel in ("sms", "both") and phone:  # staff accounts have no phone; e-mail still goes out
            await self._deliver(
                message_sender.sms_sender(self.session),
                OutboundMessage(user_id, phone, subject, body, f"OTP_{purpose}", summary),
            )

    async def send_email(self, *, user_id: int, email: str, subject: str, body: str, event_type: str) -> None:
        await self._deliver(
            message_sender.email_sender(),
            OutboundMessage(user_id, email, subject, body, event_type, subject),
        )

    async def _deliver(self, sender: MessageSender, message: OutboundMessage) -> None:
        if sender.channel == "email" and await self._enqueue_email(message):
            return
        try:
            await sender.send(message)
        except Exception as exc:  # noqa: BLE001 - delivery must never break a committed transaction
            logger.warning(
                "Message delivery failed",
                extra={"channel": sender.channel, "event_type": message.event_type, "error": type(exc).__name__},
            )
            await self._audit_failure(sender.channel, message, exc)

    async def _enqueue_email(self, message: OutboundMessage) -> bool:
        """Hand the e-mail to the RQ worker (3 retries). False → caller sends it inline."""
        def enqueue() -> bool:
            if not queue.worker_available():
                return False
            queue.get_queue().enqueue_call(
                tasks.send_email_task, args=(asdict(message),), retry=queue.EMAIL_RETRY,
                result_ttl=0, failure_ttl=settings.job_result_ttl_seconds, description=f"email:{message.event_type}",
            )
            return True

        try:
            queued = await asyncio.to_thread(enqueue)
        except Exception as exc:  # noqa: BLE001 - Redis died between the check and the enqueue
            logger.warning("Enqueue failed, sending inline", extra={"error": type(exc).__name__})
            return False
        if queued:
            logger.info("Email queued", extra={"event_type": message.event_type, "target_user_id": message.user_id})
        return queued

    # ---- in-app notifications API ---------------------------------------------------

    async def list_mine(self, user_id: int, page: int, page_size: int, unread_only: bool) -> tuple[list[NotificationRow], int, int]:
        rows, total = await self.notifications.list_for_user(user_id, (page - 1) * page_size, page_size, unread_only)
        unread = total if unread_only else await self.notifications.unread_count(user_id)
        return rows, total, unread

    async def mark_read(self, user_id: int, notification_id: int) -> NotificationRow:
        row = await self.notifications.mark_read(notification_id, user_id, datetime.now(UTC))
        if row is None:
            raise not_found("NOTIFICATION_NOT_FOUND", "Notification not found")
        await self.session.commit()
        return row

    async def read_all(self, user_id: int) -> int:
        count = await self.notifications.mark_all_read(user_id, datetime.now(UTC))
        await self.session.commit()
        return count

    async def _audit_failure(self, channel: str, message: OutboundMessage, exc: Exception) -> None:
        try:
            await self.session.rollback()
            await add_audit(
                self.session, user_id=message.user_id, action="NOTIFICATION_DELIVERY_FAILED",
                resource_type="notifications", resource_id=None,
                after={"channel": channel, "event_type": message.event_type, "error": type(exc).__name__},
            )
            await self.session.commit()
        except Exception:  # noqa: BLE001
            await self.session.rollback()
            logger.exception("Could not audit message delivery failure")
