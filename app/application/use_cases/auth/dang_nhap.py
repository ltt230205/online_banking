from datetime import UTC, datetime

from app.application.schemas.xac_thuc import LoginRequest
from app.application.services.khach_hang_hien_tai import HoSoKhachHang
from app.application.services.nhat_ky import GhiNhatKy
from app.application.services.otp import DichVuOtp
from app.application.services.phien_dang_nhap import LoginResult, cap_token
from app.application.services.thong_bao import GuiThongBao
from app.domain.loi import AppError
from app.domain.models.nguoi_dung import UserRow
from app.domain.ports.bao_mat import BamMatKhau, MaThongBao
from app.domain.ports.chung import PhienGiaoDich
from app.domain.ports.kho_du_lieu import KhoNguoiDung


class DangNhap:
    def __init__(self, phien: PhienGiaoDich, users: KhoNguoiDung, mat_khau: BamMatKhau, token: MaThongBao,
                 nhat_ky: GhiNhatKy, otp: DichVuOtp, ho_so: HoSoKhachHang, thong_bao: GuiThongBao) -> None:
        self.phien = phien
        self.users = users
        self.mat_khau = mat_khau
        self.token = token
        self.nhat_ky = nhat_ky
        self.otp = otp
        self.ho_so = ho_so
        self.thong_bao = thong_bao

    async def thuc_hien(self, data: LoginRequest) -> LoginResult:
        user = await self.users.get_by_username(data.username)
        if user is None or user.status != "ACTIVE" or not self.mat_khau.verify_password(data.password, user.password_hash):
            await self.nhat_ky.ghi(
                user_id=user.id if user else None, action="LOGIN_FAILED", resource_type="users",
                resource_id=user.id if user else None,
            )
            await self.phien.commit()
            raise AppError("INVALID_CREDENTIALS", "Invalid username or password", 401)
        if user.two_factor_enabled:
            return await self._bat_dau_hai_lop(user)
        await self.users.set_last_login(user.id, datetime.now(UTC))
        await self.nhat_ky.ghi(user_id=user.id, action="LOGIN_SUCCESS", resource_type="users", resource_id=user.id)
        await self.phien.commit()
        return LoginResult(access_token=cap_token(self.token, user))

    async def _bat_dau_hai_lop(self, user: UserRow) -> LoginResult:
        """Password already verified: send a LOGIN_2FA OTP instead of a token."""
        await self.otp.otps.invalidate_active(user.id, "LOGIN_2FA", datetime.now(UTC))
        challenge_id, code = await self.otp.create_challenge(user_id=user.id, purpose="LOGIN_2FA")
        await self.nhat_ky.ghi(user_id=user.id, action="LOGIN_2FA_CHALLENGE", resource_type="users", resource_id=user.id)
        await self.phien.commit()
        customer = await self.ho_so.customers.get_by_user_id(user.id)
        await self.thong_bao.send_otp(user_id=user.id, email=user.email, phone=customer.phone if customer else None,
                                      purpose="LOGIN_2FA", code=code, reference="đăng nhập")
        return LoginResult(challenge_id=challenge_id, code=code)
