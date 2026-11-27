from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.sql import execute, query_one, scalar
from app.domain.models.otp import OtpRow


class OtpRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, *, user_id: int, purpose: str, code_hash: str, expires_at: datetime,
                     transaction_id: int | None, payment_id: int | None) -> int:
        return await scalar(
            self.session,
            "INSERT INTO otp_codes(user_id, purpose, code_hash, expires_at, transaction_id, payment_id) "
            "VALUES (:user_id, :purpose, :hash, :expires, :transaction_id, :payment_id) RETURNING id",
            {"user_id": user_id, "purpose": purpose, "hash": code_hash, "expires": expires_at,
             "transaction_id": transaction_id, "payment_id": payment_id},
        )

    async def latest_unconsumed(self, *, user_id: int, purpose: str, transaction_id: int | None, payment_id: int | None) -> OtpRow | None:
        return await query_one(
            self.session,
            "SELECT * FROM otp_codes WHERE user_id=:user_id AND purpose=:purpose AND consumed_at IS NULL "
            "AND transaction_id IS NOT DISTINCT FROM :transaction_id "
            "AND payment_id IS NOT DISTINCT FROM :payment_id ORDER BY created_at DESC LIMIT 1 FOR UPDATE",
            {"user_id": user_id, "purpose": purpose, "transaction_id": transaction_id, "payment_id": payment_id}, OtpRow,
        )

    async def get_for_update(self, otp_id: int) -> OtpRow | None:
        return await query_one(self.session, "SELECT * FROM otp_codes WHERE id=:id FOR UPDATE", {"id": otp_id}, OtpRow)

    async def find_active_reset(self, code_hash: str, legacy_hash: str) -> OtpRow | None:
        """Uses the partial index ix_otp_codes_active_password_reset."""
        return await query_one(
            self.session,
            "SELECT * FROM otp_codes WHERE purpose='PASSWORD_RESET' AND consumed_at IS NULL "
            "AND code_hash IN (:hash, :legacy_hash) ORDER BY created_at DESC LIMIT 1 FOR UPDATE",
            {"hash": code_hash, "legacy_hash": legacy_hash}, OtpRow,
        )

    async def invalidate_active(self, user_id: int, purpose: str, at: datetime) -> None:
        await execute(
            self.session,
            "UPDATE otp_codes SET consumed_at=:at WHERE user_id=:user_id AND purpose=:purpose AND consumed_at IS NULL",
            {"user_id": user_id, "purpose": purpose, "at": at},
        )

    async def increment_failed(self, otp_id: int) -> None:
        await execute(self.session, "UPDATE otp_codes SET failed_attempts=failed_attempts+1 WHERE id=:id", {"id": otp_id})

    async def consume(self, otp_id: int, at: datetime) -> None:
        await execute(self.session, "UPDATE otp_codes SET consumed_at=:at WHERE id=:id", {"id": otp_id, "at": at})
