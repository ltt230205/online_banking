"""Background export jobs on RQ. Status and the produced file live in Redis (RQ result with a TTL);
there is no jobs table. Only the creator or an ADMIN can read a job."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

from rq.exceptions import NoSuchJobError
from rq.job import Job
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exporters import ExportFile
from app.config import settings
from app.core import queue
from app.core.exceptions import AppError, forbidden, not_found
from app.repositories.rows import UserRow
from app.schemas.job import JobCreateRequest
from app.services.audit_service import add_audit


JOB_MAX_ROWS = 100_000
KIND_RULES: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    # kind: (roles allowed, formats allowed)
    "transactions_export": (frozenset({"CUSTOMER", "EMPLOYEE", "ADMIN"}), frozenset({"csv", "xlsx"})),
    "customers_export": (frozenset({"EMPLOYEE", "ADMIN"}), frozenset({"csv", "xlsx"})),
    "admin_report": (frozenset({"ADMIN"}), frozenset({"pdf", "csv", "xlsx"})),
}


class JobService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, user: UserRow, data: JobCreateRequest) -> Job:
        roles, formats = KIND_RULES[data.kind]
        if user.role_name not in roles:
            raise forbidden()
        if data.format not in formats:
            raise AppError("UNSUPPORTED_FORMAT", f"{data.kind} supports: {', '.join(sorted(formats))}", 422)

        def enqueue() -> Job | None:
            if not queue.worker_available():
                return None
            from app.worker import tasks

            return queue.get_queue().enqueue_call(
                tasks.run_export_job, args=(data.kind, data.format, data.filters.model_dump(mode="json"), user.id),
                retry=queue.EXPORT_RETRY, timeout=600, result_ttl=settings.job_result_ttl_seconds,
                failure_ttl=settings.job_result_ttl_seconds, description=f"export:{data.kind}",
                meta={"owner_id": user.id, "kind": data.kind, "format": data.format},
            )

        job = await asyncio.to_thread(enqueue)
        if job is None:
            raise AppError("QUEUE_UNAVAILABLE", "No background worker is running; use format= on the list endpoint instead", 503)
        await add_audit(self.session, user_id=user.id, action="EXPORT_JOB_CREATED", resource_type="jobs", resource_id=job.id,
                        after={"kind": data.kind, "format": data.format})
        await self.session.commit()
        return job

    async def get(self, user: UserRow, job_id: str) -> Job:
        def fetch() -> Job | None:
            try:
                return Job.fetch(job_id, connection=queue.connection())
            except NoSuchJobError:
                return None

        try:
            job = await asyncio.to_thread(fetch)
        except Exception as exc:  # noqa: BLE001 - Redis down
            raise AppError("QUEUE_UNAVAILABLE", "Job store is unavailable", 503) from exc
        # Unknown, expired and other users' jobs look the same.
        if job is None or "owner_id" not in job.meta or (job.meta["owner_id"] != user.id and user.role_name != "ADMIN"):
            raise not_found("JOB_NOT_FOUND", "Job not found or expired")
        return job

    @staticmethod
    def describe(job: Job) -> dict[str, Any]:
        status = job.get_status(refresh=False)
        status_value = getattr(status, "value", status)
        result = job.return_value() if status_value == "finished" else None
        return {
            "job_id": job.id, "kind": job.meta.get("kind"), "format": job.meta.get("format"), "status": status_value,
            "created_at": job.created_at, "started_at": job.started_at, "ended_at": job.ended_at,
            "rows": result.get("rows") if result else None, "filename": result.get("filename") if result else None,
            "download_url": f"/api/v1/jobs/{job.id}?download=true" if result else None,
            "error": "Export failed; see server logs" if status_value == "failed" else None,
            "expires_in_seconds": settings.job_result_ttl_seconds,
        }

    @staticmethod
    def file(job: Job) -> ExportFile:
        status = getattr(job.get_status(refresh=False), "value", job.get_status(refresh=False))
        if status != "finished":
            raise AppError("JOB_NOT_READY", f"Job is {status}", 409)
        result = job.return_value()
        return ExportFile(result["content"], result["media_type"], result["filename"])


async def build_export(kind: str, fmt: str, filters: dict, user_id: int) -> dict:
    """Runs inside the worker. Re-checks the user and role, then reuses the synchronous export code."""
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from sqlalchemy.pool import NullPool

    from app.repositories.user_repository import UserRepository
    from app.services.customer_service import CustomerService
    from app.services.document_service import DocumentService
    from app.services.transaction_service import TransactionService

    # Each job runs in its own event loop: a private, unpooled engine never shares connections across loops.
    engine = create_async_engine(settings.database_url, poolclass=NullPool, hide_parameters=True)
    try:
        async with async_sessionmaker(bind=engine, expire_on_commit=False)() as session:
            user = await UserRepository(session).get(user_id)
            if user is None or user.status != "ACTIVE" or user.role_name not in KIND_RULES[kind][0]:
                raise PermissionError("Job owner is no longer allowed to run this export")
            documents = DocumentService(session)
            rows_count = None
            if kind == "transactions_export":
                rows, rows_count = await TransactionService(session).list(
                    user=user, page=1, page_size=JOB_MAX_ROWS + 1, transaction_type=filters.get("type"),
                    status=filters.get("status"), from_date=_date(filters.get("from_date")),
                    to_date=_date(filters.get("to_date")), q=filters.get("q"), sort=filters.get("sort"),
                )
                document = documents.export_transactions(rows, fmt, max_rows=JOB_MAX_ROWS)
            elif kind == "customers_export":
                rows, rows_count = await CustomerService(session).list_for_staff(
                    page=1, page_size=JOB_MAX_ROWS + 1, kyc_status=filters.get("kyc_status"),
                    q=filters.get("q"), sort=filters.get("sort"),
                )
                document = documents.export_customers(rows, fmt, max_rows=JOB_MAX_ROWS)
            else:
                document = await documents.admin_report(fmt)
        return {"filename": document.filename, "media_type": document.media_type, "content": document.content,
                "rows": rows_count, "finished_at": datetime.now(UTC).isoformat()}
    finally:
        await engine.dispose()


def _date(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None
