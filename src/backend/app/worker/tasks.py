"""Functions executed by the RQ worker (``rq worker --with-scheduler``).

They run outside the request: e-mail delivery is synchronous; export jobs open their own
async database session through ``asyncio.run``. Arguments are stored in Redis until the
job finishes; e-mail jobs are deleted on success (result_ttl=0) because their body can hold
a short-lived OTP or reset code.
"""

from __future__ import annotations

import asyncio
import json
import logging

from rq import get_current_job
from sqlalchemy import text

from app.domain.models.message import OutboundMessage
from app.infrastructure.messaging import senders


logger = logging.getLogger(__name__)


def send_email_task(payload: dict) -> None:
    message = OutboundMessage(**payload)
    try:
        senders.email_sender().send_sync(message)
    except Exception as exc:
        job = get_current_job()
        final_attempt = job is None or not getattr(job, "retries_left", None)
        logger.warning("Queued e-mail failed", extra={"event_type": message.event_type, "error": type(exc).__name__,
                                                       "final_attempt": final_attempt})
        if final_attempt:
            audit_delivery_failure(message, exc)
        raise


def audit_delivery_failure(message: OutboundMessage, exc: Exception) -> None:
    from app.infrastructure.persistence.database import SessionLocal  # imported lazily: tasks module is also imported by the API

    with SessionLocal() as session:
        session.execute(
            text("INSERT INTO audit_logs(user_id, action, resource_type, after_data) "
                 "VALUES (:user_id, 'NOTIFICATION_DELIVERY_FAILED', 'notifications', CAST(:after AS jsonb))"),
            {"user_id": message.user_id, "after": json.dumps(
                {"channel": "email", "event_type": message.event_type, "error": type(exc).__name__, "queued": True})},
        )
        session.commit()


def run_export_job(kind: str, fmt: str, filters: dict, user_id: int) -> dict:
    from app.di.background_export import build_export  # lazy: avoid importing the API stack at worker start

    return asyncio.run(build_export(kind, fmt, filters, user_id))
