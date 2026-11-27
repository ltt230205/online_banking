from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class CustomerRow:
    id: int
    user_id: int
    customer_code: str
    full_name: str
    date_of_birth: date
    identity_number: str
    phone: str
    address: str | None
    kyc_status: str
    kyc_verified_at: datetime | None
    version: int
