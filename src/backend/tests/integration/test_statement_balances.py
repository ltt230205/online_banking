"""Opening/closing balance of a statement period that has no transactions of its own."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select, text

from app.infrastructure.persistence.database import SessionLocal
from app.infrastructure.persistence.models import Account


FIRST = datetime(2020, 3, 10, tzinfo=UTC)
SECOND = datetime(2020, 5, 10, tzinfo=UTC)


@pytest.fixture
def history() -> int:
    """customer1's account with exactly two entries: 1,000,000 → 1,100,000 (March) → 1,300,000 (May)."""
    with SessionLocal.begin() as session:
        account = session.scalar(select(Account).where(Account.account_number == "1000000001"))
        account.balance = Decimal("1300000")
        session.execute(text("DELETE FROM transaction_entries WHERE account_id=:id"), {"id": account.id})
        for code, at, amount, before in (("TXN-HIST-1", FIRST, 100000, 1000000), ("TXN-HIST-2", SECOND, 200000, 1100000)):
            transaction_id = session.execute(text(
                "INSERT INTO transactions(transaction_code, transaction_type, status, destination_account_id, amount, fee, "
                "currency, initiated_by, created_at) SELECT :code, 'DEPOSIT', 'SUCCESS', :account, :amount, 0, 'VND', id, :at "
                "FROM users WHERE username='admin' RETURNING id"
            ), {"code": code, "account": account.id, "amount": amount, "at": at}).scalar_one()
            session.execute(text(
                "INSERT INTO transaction_entries(transaction_id, account_id, entry_type, amount, balance_before, "
                "balance_after, created_at) VALUES (:tx, :account, 'CREDIT', :amount, :before, :after, :at)"
            ), {"tx": transaction_id, "account": account.id, "amount": amount, "before": before,
                "after": before + amount, "at": at})
        return account.id


@pytest.mark.parametrize(
    ("from_date", "to_date", "expected"),
    [
        pytest.param("2020-01-01", "2020-02-01", "1000000", id="before-first-entry"),
        pytest.param("2020-04-01", "2020-04-30", "1100000", id="between-entries"),
        pytest.param("2020-06-01", "2020-06-30", "1300000", id="after-last-entry"),
    ],
)
def test_empty_period_uses_balance_at_that_time(client, customer_headers, history, from_date, to_date, expected):
    response = client.get(
        f"/api/v1/accounts/{history}/statement",
        headers=customer_headers,
        params={"from_date": f"{from_date}T00:00:00Z", "to_date": f"{to_date}T00:00:00Z"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["transactions"] == []
    assert Decimal(body["opening_balance"]) == Decimal(expected)
    assert Decimal(body["closing_balance"]) == Decimal(expected)
