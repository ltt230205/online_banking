from datetime import date, datetime
from decimal import Decimal

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class InvoiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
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


class InvoiceCreateRequest(BaseModel):
    """One invoice for a customer, used by the single-create endpoint and for every import row."""

    customer_code: str = Field(min_length=3, max_length=30)
    invoice_code: str | None = Field(default=None, pattern=r"^[A-Za-z0-9._-]{3,50}$")
    provider_code: str = Field(pattern=r"^[A-Z0-9_]{2,30}$")
    service_type: Literal["ELECTRICITY", "WATER", "INTERNET", "PHONE"]
    customer_reference: str = Field(min_length=1, max_length=50)
    billing_period: str | None = Field(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    amount: Decimal = Field(gt=0, le=Decimal("1000000000000"), max_digits=19, decimal_places=4)
    currency: Literal["VND"] = "VND"
    due_date: date

    @field_validator("customer_code", "provider_code", "customer_reference", "invoice_code", mode="before")
    @classmethod
    def strip(cls, value):
        return value.strip() if isinstance(value, str) else value


class AdminInvoiceResponse(InvoiceResponse):
    customer_id: int


class InvoiceImportRow(BaseModel):
    row: int
    invoice_code: str | None
    status: Literal["CREATED", "VALID", "ERROR"]
    errors: list[str] = []
    invoice_id: int | None = None


class InvoiceImportResult(BaseModel):
    dry_run: bool
    file_name: str
    total_rows: int
    valid_rows: int
    created: int
    failed: int
    rows: list[InvoiceImportRow]
