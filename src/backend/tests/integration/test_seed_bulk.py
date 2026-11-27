"""Bulk seed: ledger consistency, idempotency and usability through the API."""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import text

from app.infrastructure.persistence.database import engine
from scripts.reconcile_balances import reconcile
from scripts.seed_bulk import build_plan, seed_bulk


NOW = datetime(2026, 11, 27, 12, 0, tzinfo=UTC)


def test_plan_is_deterministic():
    first = build_plan([1, 2, 3], 3, 7, NOW)
    second = build_plan([1, 2, 3], 3, 7, NOW)
    assert [(e.at, e.kind, e.amount) for e in first.events] == [(e.at, e.kind, e.amount) for e in second.events]
    assert all(e.at < NOW for e in first.events)


def test_bulk_seed_reconciles_and_is_idempotent(client):
    delta = seed_bulk(12, 6, rng_seed=1, now=NOW)
    assert delta["customers"] == 12 and delta["transactions"] > 100
    assert seed_bulk(12, 6, rng_seed=1, now=NOW)["_total"] == 0
    grown = seed_bulk(14, 6, rng_seed=1, now=NOW)
    assert grown["customers"] == 2

    report = reconcile()
    assert report.ok, report.errors

    with engine.connect() as connection:
        kinds = {row[0] for row in connection.execute(text(
            "SELECT DISTINCT transaction_type FROM transactions WHERE transaction_code LIKE 'TXN-BULK-%'"))}
        assert {"DEPOSIT", "INTERNAL_TRANSFER", "INTERBANK_TRANSFER", "BILL_PAYMENT", "FEE"} <= kinds
        unpaid_with_payment = connection.execute(text(
            "SELECT count(*) FROM payments p JOIN invoices i ON i.id=p.invoice_id WHERE p.status='SUCCESS' AND i.status<>'PAID'"
        )).scalar_one()
        assert unpaid_with_payment == 0
        failed_with_entries = connection.execute(text(
            "SELECT count(*) FROM transactions t JOIN transaction_entries e ON e.transaction_id=t.id WHERE t.status<>'SUCCESS'"
        )).scalar_one()
        assert failed_with_entries == 0
        demo_balance = connection.execute(text("SELECT balance FROM accounts WHERE account_number='1000000001'")).scalar_one()
        assert demo_balance == Decimal("20000000")  # demo data untouched


def test_bulk_customer_can_use_reports_and_statement(client):
    seed_bulk(5, 3, rng_seed=3, now=NOW)
    token = client.post("/api/v1/auth/login", json={"username": "kh0001", "password": "Customer@123"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    account = client.get("/api/v1/accounts", headers=headers).json()[0]
    statement = client.get(
        f"/api/v1/accounts/{account['id']}/statement",
        params={"from_date": "2026-01-01T00:00:00Z", "to_date": NOW.isoformat()}, headers=headers,
    ).json()
    assert Decimal(str(statement["opening_balance"])) == 0
    assert Decimal(str(statement["closing_balance"])) == Decimal(str(account["balance"]))
    categories = client.get("/api/v1/reports/me/expenses-by-category", headers=headers).json()
    assert {row["category"] for row in categories} & {"BILL_PAYMENT", "FEE"}
    assert len(client.get("/api/v1/reports/me/monthly-expenses", headers=headers).json()) >= 2
