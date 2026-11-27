"""Row factories and fakes for service unit tests (no database, no network)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

from app.domain.models.giao_dich import TransactionRow
from app.domain.models.hoa_don import InvoiceRow, PaymentRow
from app.domain.models.khach_hang import CustomerRow
from app.domain.models.nguoi_dung import RoleRow, UserRow
from app.domain.models.otp import OtpRow
from app.domain.models.tai_khoan import AccountRow


NOW = datetime(2026, 11, 27, 12, 0, tzinfo=UTC)


def user(**overrides) -> UserRow:
    values = dict(id=10, role_id=3, username="customer1", email="customer1@bank.local", password_hash="hash",
                  status="ACTIVE", created_at=NOW, last_login_at=None, two_factor_enabled=False,
                  password_changed_at=None, role_name="CUSTOMER")
    return UserRow(**{**values, **overrides})


def customer(**overrides) -> CustomerRow:
    values = dict(id=1, user_id=10, customer_code="CUS000001", full_name="Nguyen Van A", date_of_birth=date(2000, 1, 1),
                  identity_number="079200001234", phone="0901234567", address="Ha Noi", kyc_status="VERIFIED",
                  kyc_verified_at=NOW, version=1)
    return CustomerRow(**{**values, **overrides})


def account(**overrides) -> AccountRow:
    values = dict(id=1, customer_id=1, account_number="1000000001", account_type="PAYMENT", balance=Decimal("1000000"),
                  currency="VND", status="ACTIVE", version=1, created_at=NOW, customer_name="Nguyen Van A")
    return AccountRow(**{**values, **overrides})


def transaction(**overrides) -> TransactionRow:
    values = dict(id=100, transaction_code="TXN-TEST", transaction_type="INTERNAL_TRANSFER", status="PENDING",
                  source_account_id=1, destination_account_id=2, destination_account_number="1000000002",
                  destination_bank_code="OUR_BANK", destination_account_name="Tran Thi B", amount=Decimal("200000"),
                  fee=Decimal("0"), currency="VND", description=None, created_at=NOW, completed_at=None)
    return TransactionRow(**{**values, **overrides})


def invoice(**overrides) -> InvoiceRow:
    values = dict(id=7, customer_id=1, invoice_code="INV-7", provider_code="EVN", service_type="ELECTRICITY",
                  customer_reference="PE0001", billing_period="2026-11", amount=Decimal("300000"), currency="VND",
                  due_date=date(2026, 12, 10), status="UNPAID", paid_at=None, version=1)
    return InvoiceRow(**{**values, **overrides})


def payment(**overrides) -> PaymentRow:
    values = dict(id=5, invoice_id=7, account_id=1, transaction_id=100, amount=Decimal("300000"), fee=Decimal("0"),
                  status="PENDING", created_at=NOW, completed_at=None, payment_code="PAY-TEST")
    return PaymentRow(**{**values, **overrides})


def otp(**overrides) -> OtpRow:
    values = dict(id=1, user_id=10, purpose="TRANSFER", code_hash="", transaction_id=100, payment_id=None,
                  failed_attempts=0, max_attempts=5, expires_at=datetime.now(UTC) + timedelta(minutes=5), consumed_at=None)
    return OtpRow(**{**values, **overrides})


def role(name: str = "CUSTOMER") -> RoleRow:
    return RoleRow(id={"ADMIN": 1, "EMPLOYEE": 2, "CUSTOMER": 3}[name], name=name)


def fake_session() -> MagicMock:
    session = MagicMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    return session


class FakeNotificationService:
    """Records in-app/outbound calls; replaces NotificationService inside a service module."""

    instances: list["FakeNotificationService"] = []

    def __init__(self, session) -> None:
        self.session = session
        self.in_app: list[tuple] = []
        self.otps: list[dict] = []
        self.emails: list[dict] = []
        FakeNotificationService.instances.append(self)

    async def create_in_app(self, *args) -> None:
        self.in_app.append(args)

    async def send_otp(self, **kwargs) -> None:
        self.otps.append(kwargs)

    async def send_email(self, **kwargs) -> None:
        self.emails.append(kwargs)

    @classmethod
    def all(cls, attr: str) -> list:
        return [item for instance in cls.instances for item in getattr(instance, attr)]


def with_balance(row: AccountRow, balance: str) -> AccountRow:
    return replace(row, balance=Decimal(balance))
