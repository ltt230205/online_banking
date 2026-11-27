"""Khai báo bảng cho Alembic và test; runtime không dùng ORM để đọc/ghi."""

from app.infrastructure.persistence.models.identity import Role, User, OtpCode
from app.infrastructure.persistence.models.customers import Customer, KycRequest
from app.infrastructure.persistence.models.accounts import Account, Payee
from app.infrastructure.persistence.models.transactions import Transaction, TransactionEntry
from app.infrastructure.persistence.models.billing import Invoice, Payment
from app.infrastructure.persistence.models.operations import Notification, AuditLog

__all__ = [
    "Account",
    "AuditLog",
    "Customer",
    "Invoice",
    "KycRequest",
    "Notification",
    "OtpCode",
    "Payee",
    "Payment",
    "Role",
    "Transaction",
    "TransactionEntry",
    "User",
]
