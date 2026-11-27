from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class AccountCoreRow:
    id: int
    customer_id: int
    account_number: str
    account_type: str
    balance: Decimal
    currency: str
    status: str
    version: int
    created_at: datetime


@dataclass(frozen=True)
class AccountRow(AccountCoreRow):
    """JOIN accounts + customers, including the statement display name."""

    customer_name: str


@dataclass(frozen=True)
class StatementRow:
    created_at: datetime
    transaction_code: str
    description: str | None
    entry_type: str
    amount: Decimal
    balance_before: Decimal
    balance_after: Decimal
