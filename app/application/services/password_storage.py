from datetime import UTC, datetime

from app.application.services.audit_log import GhiNhatKy
from app.application.services.otp import DichVuOtp
from app.application.services.notification import GuiThongBao
from app.domain.models.user import UserRow
from app.domain.policies.formatting import fmt_datetime
from app.domain.ports.security import BamMatKhau
from app.domain.ports.common import PhienGiaoDich
from app.domain.ports.repositories import KhoNguoiDung


class LuuMatKhauMoi:
    """Dùng cho cả đặt lại và đổi mật khẩu: lưu hash, thu hồi token cũ, ghi audit, gửi email."""

    def __init__(self, phien: PhienGiaoDich, users: KhoNguoiDung, mat_khau: BamMatKhau, otp: DichVuOtp,
                 nhat_ky: GhiNhatKy, thong_bao: GuiThongBao) -> None:
        self.phien = phien
        self.users = users
        self.mat_khau = mat_khau
        self.otp = otp
        self.nhat_ky = nhat_ky
        self.thong_bao = thong_bao

    async def luu(self, user: UserRow, new_password: str, action: str) -> datetime:
        changed_at = datetime.now(UTC).replace(microsecond=0)
        await self.users.set_password(user.id, self.mat_khau.hash_password(new_password), changed_at)
        await self.otp.otps.invalidate_active(user.id, "PASSWORD_RESET", changed_at)
        await self.nhat_ky.ghi(user_id=user.id, action=action, resource_type="users", resource_id=user.id)
        await self.phien.commit()
        await self.thong_bao.send_email(
            user_id=user.id, email=user.email, event_type=action, subject="Mật khẩu đã được thay đổi",
            body=(f"Mật khẩu của tài khoản {user.username} vừa được thay đổi lúc "
                  f"{fmt_datetime(changed_at)} (giờ Việt Nam). Các phiên đăng nhập cũ đã bị đăng xuất. "
                  "Nếu không phải bạn thực hiện, hãy liên hệ ngân hàng ngay."),
        )
        return changed_at
