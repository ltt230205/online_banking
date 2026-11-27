from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, CheckConstraint, ForeignKey, Index, Integer, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.persistence.base import Base
from app.infrastructure.persistence.models.mixins import CreatedAtMixin, SoftDeleteMixin, MONEY

if TYPE_CHECKING:
    from app.infrastructure.persistence.models.customers import Customer


class Account(CreatedAtMixin, SoftDeleteMixin, Base):
    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint("account_type IN ('CHECKING','SAVINGS')", name="valid_type"),
        CheckConstraint("status IN ('ACTIVE','LOCKED','CLOSED')", name="valid_status"),
        CheckConstraint("balance >= 0", name="nonnegative_balance"),
        CheckConstraint("char_length(currency) = 3", name="currency_length"),
        CheckConstraint("version > 0", name="positive_version"),
        Index("ix_accounts_customer_status", "customer_id", "status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    customer_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("customers.id", ondelete="RESTRICT"))
    account_number: Mapped[str] = mapped_column(String(34), unique=True)
    account_type: Mapped[str] = mapped_column(String(20), server_default="CHECKING")
    status: Mapped[str] = mapped_column(String(20), server_default="ACTIVE")
    currency: Mapped[str] = mapped_column(String(3), server_default="VND")
    balance: Mapped[Decimal] = mapped_column(MONEY, server_default="0")
    version: Mapped[int] = mapped_column(Integer, server_default="1")

    customer: Mapped[Customer] = relationship(back_populates="accounts", foreign_keys=[customer_id])


class Payee(CreatedAtMixin, SoftDeleteMixin, Base):
    __tablename__ = "payees"
    __table_args__ = (
        UniqueConstraint("customer_id", "bank_code", "account_number", name="uq_payees_owner_bank_account"),
        CheckConstraint(
            "(is_internal = false) OR linked_account_id IS NOT NULL", name="internal_has_linked_account"
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    customer_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("customers.id", ondelete="RESTRICT"))
    nickname: Mapped[str] = mapped_column(String(100))
    account_number: Mapped[str] = mapped_column(String(34))
    account_name: Mapped[str] = mapped_column(String(150))
    bank_code: Mapped[str] = mapped_column(String(20))
    is_internal: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    linked_account_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("accounts.id", ondelete="RESTRICT"))
