"""Password reset, password change and the optional login second factor.

* Reset tokens live in otp_codes (purpose PASSWORD_RESET): only an HMAC is stored, 15-minute
  expiry, single use; requesting a new one revokes the previous one.
* After a reset or change, users.password_changed_at is set and older JWTs are rejected.
* Login 2FA codes use purpose LOGIN_2FA; the client proves possession with (challenge_id, OTP).
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exporters import fmt_datetime
from app.config import settings
from app.core.exceptions import AppError
from app.core.security import create_access_token, hash_password, verify_password
from app.repositories.customer_repository import CustomerRepository
from app.repositories.rows import UserRow
from app.repositories.user_repository import UserRepository
from app.services.audit_service import add_audit
from app.services.notification_service import NotificationService
from app.services.otp_service import OtpService


@dataclass(frozen=True)
class LoginResult:
    access_token: str | None = None
    challenge_id: int | None = None
    code: str | None = None  # plain 2FA code, only for development_otp


def issue_token(user: UserRow) -> str:
    return create_access_token(user_id=user.id, username=user.username, role=user.role_name)


class AccountSecurityService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.otp = OtpService(session)
        self.notifications = NotificationService(session)

    # ---- login second factor ---------------------------------------------------------

    async def start_two_factor(self, user: UserRow) -> LoginResult:
        """Password already verified: send a LOGIN_2FA OTP instead of a token."""
        await self.otp.otps.invalidate_active(user.id, "LOGIN_2FA", datetime.now(UTC))
        challenge_id, code = await self.otp.create_challenge(user_id=user.id, purpose="LOGIN_2FA")
        await add_audit(self.session, user_id=user.id, action="LOGIN_2FA_CHALLENGE", resource_type="users", resource_id=user.id)
        await self.session.commit()
        customer = await CustomerRepository(self.session).get_by_user_id(user.id)
        await self.notifications.send_otp(user_id=user.id, email=user.email, phone=customer.phone if customer else None,
                                          purpose="LOGIN_2FA", code=code, reference="đăng nhập")
        return LoginResult(challenge_id=challenge_id, code=code)

    async def complete_two_factor(self, challenge_id: int, code: str) -> str:
        otp = await self.otp.verify_challenge(challenge_id, "LOGIN_2FA", code)
        user = await self.users.get(otp.user_id)
        if user is None or user.status != "ACTIVE" or not user.two_factor_enabled:
            raise AppError("INVALID_OTP", "OTP is invalid", 400)
        await self.users.set_last_login(user.id, datetime.now(UTC))
        await add_audit(self.session, user_id=user.id, action="LOGIN_SUCCESS", resource_type="users", resource_id=user.id,
                        after={"second_factor": True})
        await self.session.commit()
        return issue_token(user)

    async def set_two_factor(self, user: UserRow, enabled: bool, password: str) -> bool:
        if not verify_password(password, user.password_hash):
            raise AppError("INVALID_CREDENTIALS", "Password is incorrect", 401)
        await self.users.set_two_factor(user.id, enabled)
        await add_audit(self.session, user_id=user.id, action="TWO_FACTOR_ENABLED" if enabled else "TWO_FACTOR_DISABLED",
                        resource_type="users", resource_id=user.id)
        await self.session.commit()
        await self.notifications.send_email(
            user_id=user.id, email=user.email, event_type="TWO_FACTOR_CHANGED",
            subject="Xác thực hai lớp đã " + ("bật" if enabled else "tắt"),
            body=("Xác thực hai lớp khi đăng nhập đã được " + ("bật" if enabled else "tắt") + " cho tài khoản "
                  f"{user.username}. Nếu không phải bạn thực hiện, hãy đổi mật khẩu ngay."),
        )
        return enabled

    # ---- password reset / change -----------------------------------------------------

    async def forgot_password(self, email: str) -> None:
        """Same outcome for known and unknown e-mails, so the response cannot reveal accounts."""
        user = await self.users.get_by_email(email)
        if user is None or user.status != "ACTIVE":
            await add_audit(self.session, user_id=None, action="PASSWORD_RESET_REQUESTED", resource_type="users",
                            resource_id=None, after={"matched": False})
            await self.session.commit()
            return
        ttl = timedelta(minutes=settings.password_reset_ttl_minutes)
        token = await self.otp.create_reset_token(user.id, ttl)
        await add_audit(self.session, user_id=user.id, action="PASSWORD_RESET_REQUESTED", resource_type="users",
                        resource_id=user.id, after={"matched": True})
        await self.session.commit()
        await self.notifications.send_email(
            user_id=user.id, email=user.email, event_type="PASSWORD_RESET_REQUESTED", subject="Đặt lại mật khẩu",
            body=(f"Mã đặt lại mật khẩu cho tài khoản {user.username}:\n\n{token}\n\n"
                  f"Mã có hiệu lực {settings.password_reset_ttl_minutes} phút và chỉ dùng một lần. Gửi mã cùng mật khẩu "
                  "mới tới POST /api/v1/auth/reset-password. Nếu bạn không yêu cầu, hãy bỏ qua email này."),
        )

    async def reset_password(self, token: str, new_password: str) -> None:
        otp = await self.otp.consume_reset_token(token)
        user = await self.users.get(otp.user_id)
        if user is None or user.status != "ACTIVE":
            raise AppError("INVALID_RESET_TOKEN", "Reset token is invalid or already used", 400)
        await self._store_password(user, new_password, "PASSWORD_RESET")

    async def change_password(self, user: UserRow, current_password: str, new_password: str) -> str:
        if not verify_password(current_password, user.password_hash):
            raise AppError("INVALID_CREDENTIALS", "Current password is incorrect", 401)
        if current_password == new_password:
            raise AppError("PASSWORD_UNCHANGED", "New password must differ from the current one", 422)
        # The caller's old token is revoked by the change; hand back a fresh one issued after it.
        await self._store_password(user, new_password, "PASSWORD_CHANGED")
        return issue_token(user)

    async def _store_password(self, user: UserRow, new_password: str, action: str) -> datetime:
        changed_at = datetime.now(UTC).replace(microsecond=0)
        await self.users.set_password(user.id, hash_password(new_password), changed_at)
        await self.otp.otps.invalidate_active(user.id, "PASSWORD_RESET", changed_at)
        await add_audit(self.session, user_id=user.id, action=action, resource_type="users", resource_id=user.id)
        await self.session.commit()
        await self.notifications.send_email(
            user_id=user.id, email=user.email, event_type=action, subject="Mật khẩu đã được thay đổi",
            body=(f"Mật khẩu của tài khoản {user.username} vừa được thay đổi lúc "
                  f"{fmt_datetime(changed_at)} (giờ Việt Nam). Các phiên đăng nhập cũ đã bị đăng xuất. "
                  "Nếu không phải bạn thực hiện, hãy liên hệ ngân hàng ngay."),
        )
        return changed_at
