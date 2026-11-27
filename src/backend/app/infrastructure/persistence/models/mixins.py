from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Numeric, func, text
from sqlalchemy.orm import Mapped, mapped_column


MONEY = Numeric(19, 4)


class CreatedAtMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SoftDeleteMixin:
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
