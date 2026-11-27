"""Structured logging: request id, access line fields and secret redaction."""

import json
import logging

import pytest

from app.infrastructure.logging import JsonFormatter, redact_text
from test_transfers import create_transfer


@pytest.fixture
def json_logs(caplog):
    caplog.set_level(logging.DEBUG)
    formatter = JsonFormatter()

    def collect() -> list[dict]:
        return [json.loads(formatter.format(record)) for record in caplog.records]

    return collect


def test_request_id_is_generated_and_echoed(client):
    generated = client.get("/health")
    assert len(generated.headers["X-Request-ID"]) == 32
    echoed = client.get("/health", headers={"X-Request-ID": "demo-req.42"})
    assert echoed.headers["X-Request-ID"] == "demo-req.42"
    unsafe = client.get("/health", headers={"X-Request-ID": "bad id\nwith newline"})
    assert unsafe.headers["X-Request-ID"] != "bad id\nwith newline"


def test_access_log_has_structured_fields(client, customer_headers, json_logs):
    response = client.get("/api/v1/accounts", headers={**customer_headers, "X-Request-ID": "trace-1"})
    assert response.status_code == 200
    access = [r for r in json_logs() if r["logger"] == "app.access" and r["request_id"] == "trace-1"]
    assert len(access) == 1
    line = access[0]
    assert line["method"] == "GET" and line["path"] == "/api/v1/accounts" and line["status"] == 200
    assert isinstance(line["duration_ms"], float)
    assert isinstance(line["user_id"], int)
    assert line["level"] == "INFO" and line["time"].endswith("+00:00")


def test_logs_never_contain_secrets(client, json_logs):
    password = "Secret@Pass123"
    identity = "079201004567"
    phone = "0987654321"
    registered = client.post("/api/v1/auth/register", json={
        "username": "log_probe", "password": password, "email": "log_probe@example.com", "phone": phone,
        "full_name": "Log Probe", "date_of_birth": "2000-01-01", "identity_number": identity, "address": "Ha Noi",
    })
    assert registered.status_code == 201
    duplicate = client.post("/api/v1/auth/register", json={
        "username": "log_probe2", "password": password, "email": "log_probe2@example.com", "phone": phone,
        "full_name": "Log Probe", "date_of_birth": "2000-01-01", "identity_number": "079201009999", "address": "Ha Noi",
    })
    assert duplicate.status_code == 409  # IntegrityError path: bound parameters must stay hidden
    login = client.post("/api/v1/auth/login", json={"username": "customer1", "password": "Customer@123"})
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    pending = create_transfer(client, headers)
    otp = pending.json()["development_otp"]
    client.post(f"/api/v1/transfers/{pending.json()['transaction_id']}/verify-otp", headers=headers, json={"otp": "000000" if otp != "000000" else "111111"})

    dumped = "\n".join(json.dumps(record, ensure_ascii=False) for record in json_logs())
    for secret in (password, "Customer@123", identity, phone, token, otp):
        assert secret not in dumped


def test_redaction_patterns():
    text = redact_text('Bearer abc.def-123 eyJhbGciOi.eyJzdWIi.sig password=Hunter2 cccd 079201004567 phone 0987654321')
    assert "abc.def-123" not in text and "eyJhbGciOi" not in text and "Hunter2" not in text
    assert "079201004567" not in text and text.count("4567") == 1
    assert "0987654321" not in text and "4321" in text
    assert redact_text("request took 15 ms, page 2") == "request took 15 ms, page 2"


def test_json_formatter_redacts_extra_keys():
    record = logging.LogRecord("t", logging.INFO, __file__, 1, "msg", None, None)
    record.password = "x"
    record.otp = "123456"
    record.phone = "0987654321"
    payload = json.loads(JsonFormatter().format(record))
    assert payload["password"] == payload["otp"] == payload["phone"] == "[REDACTED]"
