"""Adapter RQ cho hàng đợi email và job xuất file."""

import asyncio
from dataclasses import asdict
import logging

from rq.exceptions import NoSuchJobError
from rq.job import Job

from app.config import settings
from app.domain.models.cong_viec import CongViec
from app.domain.models.tin_nhan import OutboundMessage
from app.infrastructure import queue


logger = logging.getLogger(__name__)
# Tham chiếu theo tên (RQ lưu đúng chuỗi này trong Redis) để không import ngược vào worker.
SEND_EMAIL_TASK = "app.worker.tasks.send_email_task"
RUN_EXPORT_TASK = "app.worker.tasks.run_export_job"


class HangDoiEmailRq:
    async def xep_hang(self, message: OutboundMessage) -> bool:
        """Hand the e-mail to the RQ worker (3 retries). False → caller sends it inline."""
        def enqueue() -> bool:
            if not queue.worker_available():
                return False
            queue.get_queue().enqueue_call(
                SEND_EMAIL_TASK, args=(asdict(message),), retry=queue.EMAIL_RETRY,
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


def _to_cong_viec(job: Job) -> CongViec:
    status = job.get_status(refresh=False)
    status_value = getattr(status, "value", status)
    return CongViec(
        id=job.id, owner_id=job.meta.get("owner_id"), kind=job.meta.get("kind"), format=job.meta.get("format"),
        status=status_value, created_at=job.created_at, started_at=job.started_at, ended_at=job.ended_at,
        result=job.return_value() if status_value == "finished" else None,
    )


class HangDoiXuatFileRq:
    async def tao(self, kind: str, fmt: str, filters: dict, user_id: int) -> CongViec | None:
        def enqueue() -> Job | None:
            if not queue.worker_available():
                return None
            return queue.get_queue().enqueue_call(
                RUN_EXPORT_TASK, args=(kind, fmt, filters, user_id),
                retry=queue.EXPORT_RETRY, timeout=600, result_ttl=settings.job_result_ttl_seconds,
                failure_ttl=settings.job_result_ttl_seconds, description=f"export:{kind}",
                meta={"owner_id": user_id, "kind": kind, "format": fmt},
            )

        job = await asyncio.to_thread(enqueue)
        return _to_cong_viec(job) if job is not None else None

    async def lay(self, job_id: str) -> CongViec | None:
        def fetch() -> CongViec | None:
            try:
                job = Job.fetch(job_id, connection=queue.connection())
            except NoSuchJobError:
                return None
            return _to_cong_viec(job)

        return await asyncio.to_thread(fetch)
