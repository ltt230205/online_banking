from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.persistence.base import Base
from app.infrastructure.persistence.models.mixins import MONEY


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint(
            "transaction_type IN ('DEPOSIT','WITHDRAWAL','INTERNAL_TRANSFER','INTERBANK_TRANSFER','BILL_PAYMENT','FEE','REVERSAL')",
            name="valid_type",
        ),
        CheckConstraint("status IN ('PENDING','OTP_REQUIRED','PROCESSING','SUCCESS','FAILED','CANCELLED')", name="valid_status"),
        CheckConstraint("amount > 0", name="positive_amount"),
        CheckConstraint("fee >= 0", name="nonnegative_fee"),
        CheckConstraint("source_account_id IS NULL OR destination_account_id IS NULL OR source_account_id <> destination_account_id", name="different_accounts"),
        CheckConstraint("char_length(currency) = 3", name="currency_length"),
        Index("ix_transactions_source_created", "source_account_id", "created_at"),
        Index("ix_transactions_destination_created", "destination_account_id", "created_at"),
        Index("ix_transactions_status_created", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    transaction_code: Mapped[str] = mapped_column(String(40), unique=True)
    transaction_type: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), server_default="PENDING")
    source_account_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("accounts.id", ondelete="RESTRICT"))
    destination_account_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("accounts.id", ondelete="RESTRICT"))
    destination_account_number: Mapped[str | None] = mapped_column(String(34))
    destination_bank_code: Mapped[str | None] = mapped_column(String(20))
    destination_account_name: Mapped[str | None] = mapped_column(String(150))
    amount: Mapped[Decimal] = mapped_column(MONEY)
    fee: Mapped[Decimal] = mapped_column(MONEY, server_default="0")
    currency: Mapped[str] = mapped_column(String(3), server_default="VND")
    description: Mapped[str | None] = mapped_column(String(500))
    failure_reason: Mapped[str | None] = mapped_column(String(500))
    initiated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    entries: Mapped[list[TransactionEntry]] = relationship(back_populates="transaction")


class TransactionEntry(Base):
    __tablename__ = "transaction_entries"
    __table_args__ = (
        CheckConstraint("entry_type IN ('DEBIT','CREDIT')", name="valid_type"),
        CheckConstraint("amount > 0", name="positive_amount"),
        CheckConstraint("balance_before >= 0 AND balance_after >= 0", name="nonnegative_balances"),
        CheckConstraint(
            "(entry_type = 'DEBIT' AND balance_after = balance_before - amount) OR "
            "(entry_type = 'CREDIT' AND balance_after = balance_before + amount)",
            name="balance_arithmetic",
        ),
        UniqueConstraint("transaction_id", "account_id", "entry_type", name="uq_transaction_entries_tx_account_type"),
        Index("ix_transaction_entries_account_created", "account_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    transaction_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("transactions.id", ondelete="RESTRICT"))
    account_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("accounts.id", ondelete="RESTRICT"))
    entry_type: Mapped[str] = mapped_column(String(10))
    amount: Mapped[Decimal] = mapped_column(MONEY)
    balance_before: Mapped[Decimal] = mapped_column(MONEY)
    balance_after: Mapped[Decimal] = mapped_column(MONEY)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    transaction: Mapped[Transaction] = relationship(back_populates="entries")
