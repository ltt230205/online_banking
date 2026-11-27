from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, CheckConstraint, CHAR, Date, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.persistence.base import Base
from app.infrastructure.persistence.models.mixins import SoftDeleteMixin

if TYPE_CHECKING:
    from app.infrastructure.persistence.models.accounts import Account
    from app.infrastructure.persistence.models.identity import User


class Customer(SoftDeleteMixin, Base):
    __tablename__ = "customers"
    __table_args__ = (
        CheckConstraint("kyc_status IN ('NOT_SUBMITTED','PENDING','VERIFIED','REJECTED')", name="valid_kyc_status"),
        CheckConstraint("version > 0", name="positive_version"),
        Index("ix_customers_kyc_status", "kyc_status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="RESTRICT"), unique=True)
    customer_code: Mapped[str] = mapped_column(String(30), unique=True)
    full_name: Mapped[str] = mapped_column(String(150))
    date_of_birth: Mapped[date] = mapped_column(Date)
    identity_number: Mapped[str] = mapped_column(Text)
    phone: Mapped[str] = mapped_column(Text)
    identity_number_hash: Mapped[str] = mapped_column(CHAR(64), unique=True)
    phone_hash: Mapped[str] = mapped_column(CHAR(64), unique=True)
    address: Mapped[str | None] = mapped_column(Text)
    kyc_status: Mapped[str] = mapped_column(String(20), server_default="NOT_SUBMITTED")
    kyc_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, server_default="1")

    user: Mapped[User] = relationship(foreign_keys=[user_id])
    accounts: Mapped[list[Account]] = relationship(back_populates="customer")


class KycRequest(Base):
    __tablename__ = "kyc_requests"
    __table_args__ = (
        CheckConstraint("status IN ('PENDING','APPROVED','REJECTED')", name="valid_status"),
        Index("ix_kyc_requests_customer_status", "customer_id", "status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    customer_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("customers.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(20), server_default="PENDING")
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    reviewed_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="RESTRICT"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejection_reason: Mapped[str | None] = mapped_column(Text)
