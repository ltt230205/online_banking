"""In-app notification inbox, queued e-mail delivery and background export jobs (RQ on Redis)."""

import io
from uuid import uuid4

import pytest
from redis import Redis
from rq import Queue, Retry, SimpleWorker
from rq.timeouts import TimerDeathPenalty
from sqlalchemy import select

from app.core.config import settings
from app.infrastructure import queue
from app.infrastructure.persistence.database import SessionLocal
from app.infrastructure.persistence.models import AuditLog
from fakes import RecordingEmailSender
from test_documents import completed_transfer, login
from test_transfers import create_transfer


def bearer(response):
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


# ---- inbox ---------------------------------------------------------------------------

def test_inbox_unread_counter_and_read_state(client, customer_headers):
    completed_transfer(client, customer_headers)
    inbox = client.get("/api/v1/notifications/me", headers=customer_headers).json()
    assert inbox["total"] >= 2 and inbox["unread_count"] == inbox["total"]
    assert inbox["items"][0]["event_type"] == "TRANSFER_SUCCESS" and inbox["items"][0]["is_read"] is False

    first = inbox["items"][0]["id"]
    read = client.post(f"/api/v1/notifications/{first}/read", headers=customer_headers).json()
    assert read["is_read"] is True and read["read_at"]
    again = client.post(f"/api/v1/notifications/{first}/read", headers=customer_headers).json()
    assert again["read_at"] == read["read_at"]  # first read time is kept

    unread = client.get("/api/v1/notifications/me", headers=customer_headers, params={"unread_only": True}).json()
    assert unread["total"] == inbox["total"] - 1 == unread["unread_count"]
    assert all(not item["is_read"] for item in unread["items"])

    other = login(client, "customer2", "Customer@123")
    assert client.post(f"/api/v1/notifications/{first}/read", headers=other).status_code == 404
    done = client.post("/api/v1/notifications/read-all", headers=customer_headers).json()
    assert done == {"marked_read": inbox["total"] - 1, "unread_count": 0}
    assert client.get("/api/v1/notifications/me", headers=customer_headers).json()["unread_count"] == 0
    assert client.get("/api/v1/notifications/me").status_code == 401


# ---- queue fixtures ------------------------------------------------------------------------

def redis_available() -> bool:
    try:
        return Redis.from_url(settings.redis_url, socket_connect_timeout=0.3).ping()
    except Exception:
        return False


@pytest.fixture
def job_queue(monkeypatch):
    """An isolated RQ queue on the real Redis, with a test-thread worker run on demand."""
    if not redis_available():
        pytest.skip("Redis is not running")
    monkeypatch.setattr(settings, "queue_enabled", True)
    monkeypatch.setattr(settings, "queue_name", f"ob-test-{uuid4().hex[:8]}")
    monkeypatch.setattr(queue, "worker_available", lambda: True)
    queue.reset()
    rq_queue = Queue(settings.queue_name, connection=queue.connection())

    def run_worker():
        worker = SimpleWorker([rq_queue], connection=queue.connection())
        worker.death_penalty_class = TimerDeathPenalty  # Windows has no SIGALRM
        worker.work(burst=True)

    yield run_worker
    rq_queue.empty()
    queue.reset()


# ---- queued e-mail ---------------------------------------------------------------------------

def test_otp_email_goes_through_the_queue(client, customer_headers, outbox, job_queue):
    pending = create_transfer(client, customer_headers)
    assert pending.status_code == 201 and outbox == []  # handed to the queue, not sent inline
    job_queue()
    assert [m.event_type for m in outbox] == ["OTP_TRANSFER"]
    assert pending.json()["development_otp"] in outbox[0].body


def test_queued_email_retries_then_audits(client, customer_headers, outbox, job_queue, monkeypatch):
    from app.infrastructure.messaging import senders
    monkeypatch.setattr(senders, "email_sender", lambda: RecordingEmailSender(outbox, fail=True))
    monkeypatch.setattr(queue, "EMAIL_RETRY", Retry(max=2))  # no interval: retried within one burst
    assert create_transfer(client, customer_headers).status_code == 201
    job_queue()
    with SessionLocal() as session:
        failures = session.scalars(select(AuditLog).where(AuditLog.action == "NOTIFICATION_DELIVERY_FAILED")).all()
    assert len(failures) == 1 and failures[0].after_data["queued"] is True  # audited once, after the last retry


def test_email_is_sent_inline_without_worker(client, customer_headers, outbox, monkeypatch):
    monkeypatch.setattr(settings, "queue_enabled", True)
    monkeypatch.setattr(settings, "redis_url", "redis://127.0.0.1:1/0")  # Redis down
    queue.reset()
    try:
        assert create_transfer(client, customer_headers).status_code == 201
        assert [m.event_type for m in outbox] == ["OTP_TRANSFER"]
    finally:
        queue.reset()


# ---- export jobs ------------------------------------------------------------------------------

def test_export_job_lifecycle_and_access(client, customer_headers, job_queue):
    completed_transfer(client, customer_headers)
    created = client.post("/api/v1/jobs", headers=customer_headers,
                          json={"kind": "transactions_export", "format": "csv", "filters": {"type": "INTERNAL_TRANSFER"}})
    assert created.status_code == 202 and created.json()["status"] == "queued"
    job_id = created.json()["job_id"]
    url = f"/api/v1/jobs/{job_id}"
    assert client.get(url, headers=customer_headers, params={"download": True}).json()["error"]["code"] == "JOB_NOT_READY"

    job_queue()
    status = client.get(url, headers=customer_headers).json()
    assert status["status"] == "finished" and status["rows"] >= 1 and status["download_url"].endswith("download=true")
    file = client.get(url, headers=customer_headers, params={"download": True})
    assert file.headers["content-type"].startswith("text/csv") and file.content.startswith("﻿".encode())
    assert len(file.content.decode("utf-8-sig").strip().splitlines()) == status["rows"] + 1

    assert client.get(url, headers=login(client, "customer2", "Customer@123")).status_code == 404
    assert client.get(url, headers=login(client, "admin", "Admin@123")).status_code == 200
    assert client.get("/api/v1/jobs/does-not-exist", headers=customer_headers).status_code == 404


def test_export_job_rules(client, customer_headers, job_queue):
    admin = login(client, "admin", "Admin@123")
    assert client.post("/api/v1/jobs", headers=customer_headers, json={"kind": "customers_export", "format": "csv"}).status_code == 403
    assert client.post("/api/v1/jobs", headers=customer_headers, json={"kind": "transactions_export", "format": "pdf"}).status_code == 422
    report = client.post("/api/v1/jobs", headers=admin, json={"kind": "admin_report", "format": "xlsx"}).json()
    job_queue()
    downloaded = client.get(f"/api/v1/jobs/{report['job_id']}", headers=admin, params={"download": True})
    from openpyxl import load_workbook
    assert load_workbook(io.BytesIO(downloaded.content)).sheetnames == ["Tổng quan", "Theo loại", "Theo tháng"]


def test_jobs_answer_503_without_worker(client, customer_headers, monkeypatch):
    monkeypatch.setattr(settings, "queue_enabled", True)
    monkeypatch.setattr(queue, "worker_available", lambda: False)
    response = client.post("/api/v1/jobs", headers=customer_headers, json={"kind": "transactions_export", "format": "csv"})
    assert response.status_code == 503 and response.json()["error"]["code"] == "QUEUE_UNAVAILABLE"


def test_dead_worker_left_in_registry_is_not_available(monkeypatch):
    """A killed worker stays in the registry set after its heartbeat key expired."""
    if not redis_available():
        pytest.skip("Redis is not running")
    monkeypatch.setattr(settings, "queue_enabled", True)
    monkeypatch.setattr(settings, "queue_name", f"ob-test-{uuid4().hex[:8]}")
    queue.reset()
    redis = queue.connection()
    registry, key = f"rq:workers:{settings.queue_name}", f"rq:worker:{uuid4().hex}"
    try:
        assert queue.worker_available() is False  # nobody registered
        redis.sadd(registry, key)
        assert queue.worker_available() is False  # registered but dead
        redis.hset(key, "state", "idle")
        redis.expire(key, 30)
        assert queue.worker_available() is True   # heartbeat key present
    finally:
        redis.delete(registry, key)
        queue.reset()
