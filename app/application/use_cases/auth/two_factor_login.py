from datetime import UTC, datetime

from app.application.services.audit_log import GhiNhatKy
from app.application.services.otp import DichVuOtp
from app.application.services.login_session import cap_token
from app.domain.errors import AppError
from app.domain.ports.security import MaThongBao
from app.domain.ports.common import PhienGiaoDich
from app.domain.ports.repositories import KhoNguoiDung


class DangNhapHaiLop:
    def __init__(self, phien: PhienGiaoDich, users: KhoNguoiDung, token: MaThongBao, otp: DichVuOtp,
                 nhat_ky: GhiNhatKy) -> None:
        self.phien = phien
        self.users = users
        self.token = token
        self.otp = otp
        self.nhat_ky = nhat_ky

    async def thuc_hien(self, challenge_id: int, code: str) -> str:
        otp = await self.otp.verify_challenge(challenge_id, "LOGIN_2FA", code)
        user = await self.users.get(otp.user_id)
        if user is None or user.status != "ACTIVE" or not user.two_factor_enabled:
            raise AppError("INVALID_OTP", "OTP is invalid", 400)
        await self.users.set_last_login(user.id, datetime.now(UTC))
        await self.nhat_ky.ghi(user_id=user.id, action="LOGIN_SUCCESS", resource_type="users", resource_id=user.id,
                               after={"second_factor": True})
        await self.phien.commit()
        return cap_token(self.token, user)
