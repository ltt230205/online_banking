from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Index, SmallInteger, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.persistence.base import Base
from app.infrastructure.persistence.models.mixins import CreatedAtMixin, SoftDeleteMixin


class Role(Base):
    __tablename__ = "roles"
    __table_args__ = (CheckConstraint("name IN ('ADMIN','EMPLOYEE','CUSTOMER')", name="valid_name"),)

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(30), unique=True)


class User(CreatedAtMixin, SoftDeleteMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("status IN ('PENDING','ACTIVE','LOCKED','DISABLED')", name="valid_status"),
        Index("ix_users_active_username", "username", postgresql_where=text("is_deleted = false")),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    role_id: Mapped[int] = mapped_column(SmallInteger, ForeignKey("roles.id", ondelete="RESTRICT"))
    username: Mapped[str] = mapped_column(String(50), unique=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20), server_default="PENDING")
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    two_factor_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    # Access tokens issued before this instant are rejected (password reset/change).
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    role: Mapped[Role] = relationship()


class OtpCode(Base):
    __tablename__ = "otp_codes"
    __table_args__ = (
        CheckConstraint("purpose IN ('LOGIN_2FA','TRANSFER','BILL_PAYMENT','PASSWORD_RESET')", name="valid_purpose"),
        CheckConstraint("failed_attempts >= 0 AND failed_attempts <= max_attempts", name="valid_attempts"),
        CheckConstraint("max_attempts > 0", name="positive_max_attempts"),
        CheckConstraint("expires_at > created_at", name="valid_expiry"),
        CheckConstraint("num_nonnulls(transaction_id, payment_id) <= 1", name="single_business_target"),
        Index("ix_otp_codes_user_purpose_created", "user_id", "purpose", "created_at"),
        Index(
            "ix_otp_codes_active_password_reset", "code_hash",
            postgresql_where=text("purpose = 'PASSWORD_RESET' AND consumed_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="RESTRICT"))
    purpose: Mapped[str] = mapped_column(String(30))
    code_hash: Mapped[str] = mapped_column(String(255))
    transaction_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("transactions.id", ondelete="RESTRICT"))
    payment_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("payments.id", ondelete="RESTRICT"))
    failed_attempts: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    max_attempts: Mapped[int] = mapped_column(SmallInteger, server_default="5")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
