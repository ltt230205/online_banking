from datetime import UTC, datetime, timedelta
import secrets

from app.domain.errors import AppError
from app.domain.models.otp import OtpRow
from app.domain.ports.security import MaOtp
from app.domain.ports.common import PhienGiaoDich
from app.domain.ports.repositories import KhoOtp


OTP_TTL = timedelta(minutes=5)


class DichVuOtp:
    """Codes and tokens in otp_codes. Only an HMAC of the code is stored; the plain value
    leaves this service once, to be delivered to the user, and is never logged."""

    def __init__(self, phien: PhienGiaoDich, otps: KhoOtp, ma: MaOtp) -> None:
        self.phien = phien
        self.otps = otps
        self.ma = ma

    async def create(self, *, user_id: int, purpose: str, transaction_id: int | None = None, payment_id: int | None = None) -> str:
        return (await self.create_challenge(user_id=user_id, purpose=purpose, transaction_id=transaction_id,
                                            payment_id=payment_id))[1]

    async def create_challenge(self, *, user_id: int, purpose: str, transaction_id: int | None = None,
                               payment_id: int | None = None, ttl: timedelta = OTP_TTL,
                               code: str | None = None) -> tuple[int, str]:
        """Store a new code; return (otp row id, plain code). ``code`` overrides the 6-digit OTP (reset tokens)."""
        code = code or self.ma.generate_otp()
        otp_id = await self.otps.create(
            user_id=user_id, purpose=purpose, code_hash=self.ma.hash_otp(code),
            transaction_id=transaction_id, payment_id=payment_id, expires_at=datetime.now(UTC) + ttl,
        )
        return otp_id, code

    async def create_reset_token(self, user_id: int, ttl: timedelta) -> str:
        """A long random token (not a 6-digit OTP); earlier unused reset tokens are revoked."""
        await self.otps.invalidate_active(user_id, "PASSWORD_RESET", datetime.now(UTC))
        return (await self.create_challenge(user_id=user_id, purpose="PASSWORD_RESET", ttl=ttl,
                                            code=secrets.token_urlsafe(32)))[1]

    async def verify(self, *, user_id: int, purpose: str, code: str,
                     transaction_id: int | None = None, payment_id: int | None = None) -> OtpRow:
        otp = await self.otps.latest_unconsumed(
            user_id=user_id, purpose=purpose, transaction_id=transaction_id, payment_id=payment_id,
        )
        return await self._check(otp, code)

    async def verify_challenge(self, otp_id: int, purpose: str, code: str) -> OtpRow:
        """Verify a code addressed by its row id (login 2FA challenge)."""
        otp = await self.otps.get_for_update(otp_id)
        if otp is not None and (otp.purpose != purpose or otp.consumed_at is not None):
            otp = None
        return await self._check(otp, code)

    async def consume_reset_token(self, token: str) -> OtpRow:
        otp = await self.otps.find_active_reset(self.ma.hash_otp(token), self.ma.legacy_otp_hash(token))
        if otp is None:
            raise AppError("INVALID_RESET_TOKEN", "Reset token is invalid or already used", 400)
        now = datetime.now(UTC)
        if otp.expires_at <= now:
            raise AppError("RESET_TOKEN_EXPIRED", "Reset token has expired", 400)
        await self.otps.consume(otp.id, now)
        return otp

    async def _check(self, otp: OtpRow | None, code: str) -> OtpRow:
        if otp is None:
            raise AppError("INVALID_OTP", "OTP is invalid", 400)
        now = datetime.now(UTC)
        if otp.expires_at <= now:
            raise AppError("OTP_EXPIRED", "OTP has expired", 400)
        if otp.failed_attempts >= otp.max_attempts:
            raise AppError("INVALID_OTP", "OTP attempt limit exceeded", 400)
        if not self.ma.verify_otp_hash(code, otp.code_hash):
            await self.otps.increment_failed(otp.id)
            await self.phien.commit()
            raise AppError("INVALID_OTP", "OTP is invalid", 400)
        await self.otps.consume(otp.id, now)
        return otp


def otp_cho_moi_truong_phat_trien(code: str, app_env: str) -> str | None:
    return code if app_env.lower() == "development" else None
