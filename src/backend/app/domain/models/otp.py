from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class OtpRow:
    id: int
    user_id: int
    purpose: str
    code_hash: str
    transaction_id: int | None
    payment_id: int | None
    failed_attempts: int
    max_attempts: int
    expires_at: datetime
    consumed_at: datetime | None
