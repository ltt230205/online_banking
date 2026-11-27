from app.application.services.password_storage import LuuMatKhauMoi
from app.application.services.login_session import cap_token
from app.domain.errors import AppError
from app.domain.models.user import UserRow
from app.domain.ports.security import BamMatKhau, MaThongBao


class DoiMatKhau:
    def __init__(self, mat_khau: BamMatKhau, token: MaThongBao, luu_mat_khau: LuuMatKhauMoi) -> None:
        self.mat_khau = mat_khau
        self.token = token
        self.luu_mat_khau = luu_mat_khau

    async def thuc_hien(self, user: UserRow, current_password: str, new_password: str) -> str:
        if not self.mat_khau.verify_password(current_password, user.password_hash):
            raise AppError("INVALID_CREDENTIALS", "Current password is incorrect", 401)
        if current_password == new_password:
            raise AppError("PASSWORD_UNCHANGED", "New password must differ from the current one", 422)
        # The caller's old token is revoked by the change; hand back a fresh one issued after it.
        await self.luu_mat_khau.luu(user, new_password, "PASSWORD_CHANGED")
        return cap_token(self.token, user)
