from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class PayeeRow:
    id: int
    customer_id: int
    nickname: str
    account_number: str
    account_name: str
    bank_code: str
    is_internal: bool
    linked_account_id: int | None
    created_at: datetime
