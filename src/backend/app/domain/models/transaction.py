from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class TransactionRow:
    id: int
    transaction_code: str
    transaction_type: str
    status: str
    source_account_id: int | None
    destination_account_id: int | None
    destination_account_number: str | None
    destination_bank_code: str | None
    destination_account_name: str | None
    amount: Decimal
    fee: Decimal
    currency: str
    description: str | None
    created_at: datetime
    completed_at: datetime | None
