from app.application.services.password_storage import LuuMatKhauMoi
from app.application.services.otp import DichVuOtp
from app.domain.errors import AppError
from app.domain.ports.repositories import KhoNguoiDung


class DatLaiMatKhau:
    def __init__(self, users: KhoNguoiDung, otp: DichVuOtp, luu_mat_khau: LuuMatKhauMoi) -> None:
        self.users = users
        self.otp = otp
        self.luu_mat_khau = luu_mat_khau

    async def thuc_hien(self, token: str, new_password: str) -> None:
        otp = await self.otp.consume_reset_token(token)
        user = await self.users.get(otp.user_id)
        if user is None or user.status != "ACTIVE":
            raise AppError("INVALID_RESET_TOKEN", "Reset token is invalid or already used", 400)
        await self.luu_mat_khau.luu(user, new_password, "PASSWORD_RESET")
