"""CORS, security headers, rate limiting, Redis cache (with fallback) and the catalog endpoint."""

import time
from uuid import uuid4

from pydantic import ValidationError
import pytest
from redis import Redis
from sqlalchemy import text

from app.common.cache import cache
from app.config import Settings, settings
from app.core.rate_limit import limiter
from app.db.session import engine
from app.services import catalog_service
from test_transfers import create_transfer


# ---- headers and CORS ----------------------------------------------------------

def test_security_headers_on_json_and_html(client):
    health = client.get("/health")
    assert health.headers["X-Content-Type-Options"] == "nosniff"
    assert health.headers["X-Frame-Options"] == "DENY"
    assert health.headers["Referrer-Policy"] == "no-referrer"
    assert "Content-Security-Policy" not in health.headers
    docs = client.get("/docs")
    assert "cdn.jsdelivr.net" in docs.headers["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in docs.headers["Content-Security-Policy"]
    api = client.get("/api/v1/auth/me")
    assert api.headers["Cache-Control"] == "no-store"


def test_cors_allows_only_configured_origins(client):
    allowed = client.options("/api/v1/accounts", headers={
        "Origin": "http://localhost:8000", "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "Authorization",
    })
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:8000"
    denied = client.get("/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in denied.headers


def test_wildcard_cors_rejected_in_production():
    with pytest.raises(ValidationError):
        Settings(app_env="production", cors_origins="*", postgres_db="x", postgres_user="x", postgres_password="x")
    assert Settings(app_env="development", cors_origins="*", postgres_db="x", postgres_user="x",
                    postgres_password="x").cors_origin_list == ["*"]


# ---- rate limiting -------------------------------------------------------------

@pytest.fixture
def rate_limited():
    limiter.reset()
    limiter.enabled = True
    yield
    limiter.enabled = False
    limiter.reset()


def test_login_and_token_share_a_limit(client, rate_limited):
    for _ in range(10):
        assert client.post("/api/v1/auth/login", json={"username": "customer1", "password": "Wrong@123"}).status_code == 401
    blocked = client.post("/api/v1/auth/login", json={"username": "customer1", "password": "Customer@123"})
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "RATE_LIMITED" and blocked.json()["success"] is False
    assert int(blocked.headers["Retry-After"]) > 0
    form = client.post("/api/v1/auth/token", data={"username": "customer1", "password": "Customer@123"})
    assert form.status_code == 429


def test_verify_otp_is_rate_limited(client, customer_headers, rate_limited):
    statuses = [client.post("/api/v1/transfers/999999/verify-otp", headers=customer_headers,
                            json={"otp": "000000"}).status_code for _ in range(11)]
    assert statuses[:10] == [404] * 10 and statuses[10] == 429


# ---- cache -------------------------------------------------------------------------

def redis_available() -> bool:
    try:
        return Redis.from_url(settings.redis_url, socket_connect_timeout=0.3).ping()
    except Exception:
        return False


@pytest.fixture
def real_cache(monkeypatch):
    if not redis_available():
        pytest.skip("Redis is not running")
    prefix = f"ob-test-{uuid4().hex[:8]}"
    monkeypatch.setattr(settings, "cache_enabled", True)
    monkeypatch.setattr(settings, "cache_prefix", prefix)
    cache.reset_backoff()
    yield Redis.from_url(settings.redis_url)
    client = Redis.from_url(settings.redis_url)
    keys = list(client.scan_iter(f"{prefix}:*"))
    if keys:
        client.delete(*keys)
    cache.reset_backoff()


def summary(client, headers):
    response = client.get("/api/v1/reports/me/summary", headers=headers)
    assert response.status_code == 200
    return response.json()


def test_report_cache_hits_and_is_invalidated_after_success(client, customer_headers, real_cache):
    first = summary(client, customer_headers)
    assert any(key.endswith(b":summary") for key in real_cache.scan_iter(f"{settings.cache_prefix}:*"))
    with engine.begin() as connection:  # change data behind the cache's back
        connection.execute(text("UPDATE accounts SET balance = balance + 1 WHERE account_number='1000000001'"))
    assert summary(client, customer_headers) == first  # served from cache

    pending = create_transfer(client, customer_headers, amount="100000")
    done = client.post(f"/api/v1/transfers/{pending.json()['transaction_id']}/verify-otp", headers=customer_headers,
                       json={"otp": pending.json()["development_otp"]})
    assert done.status_code == 200
    after = summary(client, customer_headers)
    assert float(after["total_expense"]) == float(first["total_expense"]) + 100000
    assert float(after["total_balance"]) == float(first["total_balance"]) + 1 - 100000


def test_api_works_when_redis_is_down(client, customer_headers, monkeypatch):
    monkeypatch.setattr(settings, "cache_enabled", True)
    monkeypatch.setattr(settings, "redis_url", "redis://127.0.0.1:1/0")
    monkeypatch.setattr(cache, "_client", None)
    cache.reset_backoff()
    try:
        started = time.perf_counter()
        assert summary(client, customer_headers)["transaction_count"] >= 0
        assert client.get("/api/v1/catalogs", headers=customer_headers).status_code == 200
        assert time.perf_counter() - started < 3
        assert not cache.enabled  # backing off instead of retrying on every request
    finally:
        monkeypatch.setattr(cache, "_client", None)
        cache.reset_backoff()


# ---- catalogs ----------------------------------------------------------------------

def test_catalog_requires_login_and_lists_reference_data(client, customer_headers):
    assert client.get("/api/v1/catalogs").status_code == 401
    body = client.get("/api/v1/catalogs", headers=customer_headers).json()
    banks = {bank["code"]: bank for bank in body["banks"]}
    assert banks["OUR_BANK"]["internal"] and not banks["VCB"]["internal"]
    assert {"EVN", "SAWACO", "VNPT", "VIETTEL"} <= {p["provider_code"] for p in body["invoice_providers"]}
    assert "BILL_PAYMENT" in body["transaction_types"]


@pytest.mark.parametrize(("constraint", "values"), [
    ("ck_transactions_valid_type", catalog_service.TRANSACTION_TYPES),
    ("ck_transactions_valid_status", catalog_service.TRANSACTION_STATUSES),
    ("ck_invoices_valid_service_type", catalog_service.SERVICE_TYPES),
    ("ck_invoices_valid_status", catalog_service.INVOICE_STATUSES),
    ("ck_accounts_valid_type", catalog_service.ACCOUNT_TYPES),
    ("ck_customers_valid_kyc_status", catalog_service.KYC_STATUSES),
])
def test_catalog_values_match_check_constraints(constraint, values):
    with engine.connect() as connection:
        definition = connection.execute(
            text("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname=:name"), {"name": constraint},
        ).scalar_one()
    quoted = {part.split("'")[1] for part in definition.split("ARRAY[")[1].split(",")}
    assert quoted == set(values)
