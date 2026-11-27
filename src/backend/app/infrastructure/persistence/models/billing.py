from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import BigInteger, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.persistence.base import Base
from app.infrastructure.persistence.models.mixins import SoftDeleteMixin, MONEY


class Invoice(SoftDeleteMixin, Base):
    __tablename__ = "invoices"
    __table_args__ = (
        CheckConstraint("service_type IN ('ELECTRICITY','WATER','INTERNET','PHONE')", name="valid_service_type"),
        CheckConstraint("status IN ('UNPAID','PENDING','PAID','OVERDUE','CANCELLED')", name="valid_status"),
        CheckConstraint("amount > 0", name="positive_amount"),
        CheckConstraint("version > 0", name="positive_version"),
        CheckConstraint("char_length(currency) = 3", name="currency_length"),
        Index("ix_invoices_customer_status", "customer_id", "status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    customer_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("customers.id", ondelete="RESTRICT"))
    invoice_code: Mapped[str] = mapped_column(String(50), unique=True)
    provider_code: Mapped[str] = mapped_column(String(30))
    service_type: Mapped[str] = mapped_column(String(20))
    customer_reference: Mapped[str] = mapped_column(String(50))
    billing_period: Mapped[str | None] = mapped_column(String(20))
    amount: Mapped[Decimal] = mapped_column(MONEY)
    currency: Mapped[str] = mapped_column(String(3), server_default="VND")
    due_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), server_default="UNPAID")
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, server_default="1")


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("status IN ('PENDING','OTP_REQUIRED','PROCESSING','SUCCESS','FAILED','CANCELLED')", name="valid_status"),
        CheckConstraint("amount > 0", name="positive_amount"),
        CheckConstraint("fee >= 0", name="nonnegative_fee"),
        Index("ix_payments_account_created", "account_id", "created_at"),
        Index(
            "uq_payments_successful_invoice",
            "invoice_id",
            unique=True,
            postgresql_where=text("status = 'SUCCESS'"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    payment_code: Mapped[str] = mapped_column(String(40), unique=True)
    invoice_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("invoices.id", ondelete="RESTRICT"))
    account_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("accounts.id", ondelete="RESTRICT"))
    transaction_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("transactions.id", ondelete="RESTRICT"), unique=True)
    amount: Mapped[Decimal] = mapped_column(MONEY)
    fee: Mapped[Decimal] = mapped_column(MONEY, server_default="0")
    status: Mapped[str] = mapped_column(String(20), server_default="PENDING")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
