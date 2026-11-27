from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal


@dataclass(frozen=True)
class InvoiceRow:
    id: int
    customer_id: int
    invoice_code: str
    provider_code: str
    service_type: str
    customer_reference: str
    billing_period: str | None
    amount: Decimal
    currency: str
    due_date: date
    status: str
    paid_at: datetime | None
    version: int


@dataclass(frozen=True)
class PaymentRow:
    id: int
    invoice_id: int
    account_id: int
    transaction_id: int
    amount: Decimal
    fee: Decimal
    status: str
    created_at: datetime
    completed_at: datetime | None
    payment_code: str


@dataclass(frozen=True)
class InvoiceProviderRow:
    provider_code: str
    service_type: str
    invoice_count: int
