from app.application.services.nhat_ky import GhiNhatKy
from app.application.services.thong_bao import GuiThongBao
from app.domain.loi import AppError
from app.domain.models.nguoi_dung import UserRow
from app.domain.ports.bao_mat import BamMatKhau
from app.domain.ports.chung import PhienGiaoDich
from app.domain.ports.kho_du_lieu import KhoNguoiDung


class CaiDatHaiLop:
    def __init__(self, phien: PhienGiaoDich, users: KhoNguoiDung, mat_khau: BamMatKhau, nhat_ky: GhiNhatKy,
                 thong_bao: GuiThongBao) -> None:
        self.phien = phien
        self.users = users
        self.mat_khau = mat_khau
        self.nhat_ky = nhat_ky
        self.thong_bao = thong_bao

    async def thuc_hien(self, user: UserRow, enabled: bool, password: str) -> bool:
        if not self.mat_khau.verify_password(password, user.password_hash):
            raise AppError("INVALID_CREDENTIALS", "Password is incorrect", 401)
        await self.users.set_two_factor(user.id, enabled)
        await self.nhat_ky.ghi(user_id=user.id, action="TWO_FACTOR_ENABLED" if enabled else "TWO_FACTOR_DISABLED",
                               resource_type="users", resource_id=user.id)
        await self.phien.commit()
        await self.thong_bao.send_email(
            user_id=user.id, email=user.email, event_type="TWO_FACTOR_CHANGED",
            subject="Xác thực hai lớp đã " + ("bật" if enabled else "tắt"),
            body=("Xác thực hai lớp khi đăng nhập đã được " + ("bật" if enabled else "tắt") + " cho tài khoản "
                  f"{user.username}. Nếu không phải bạn thực hiện, hãy đổi mật khẩu ngay."),
        )
        return enabled
