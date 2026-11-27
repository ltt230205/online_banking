from datetime import timedelta

from app.application.services.audit_log import GhiNhatKy
from app.application.services.otp import DichVuOtp
from app.application.services.notification import GuiThongBao
from app.domain.ports.common import CauHinh, PhienGiaoDich
from app.domain.ports.repositories import KhoNguoiDung


class QuenMatKhau:
    def __init__(self, phien: PhienGiaoDich, users: KhoNguoiDung, otp: DichVuOtp, nhat_ky: GhiNhatKy,
                 thong_bao: GuiThongBao, cau_hinh: CauHinh) -> None:
        self.phien = phien
        self.users = users
        self.otp = otp
        self.nhat_ky = nhat_ky
        self.thong_bao = thong_bao
        self.cau_hinh = cau_hinh

    async def thuc_hien(self, email: str) -> None:
        """Same outcome for known and unknown e-mails, so the response cannot reveal accounts."""
        user = await self.users.get_by_email(email)
        if user is None or user.status != "ACTIVE":
            await self.nhat_ky.ghi(user_id=None, action="PASSWORD_RESET_REQUESTED", resource_type="users",
                                   resource_id=None, after={"matched": False})
            await self.phien.commit()
            return
        ttl = timedelta(minutes=self.cau_hinh.password_reset_ttl_minutes)
        token = await self.otp.create_reset_token(user.id, ttl)
        await self.nhat_ky.ghi(user_id=user.id, action="PASSWORD_RESET_REQUESTED", resource_type="users",
                               resource_id=user.id, after={"matched": True})
        await self.phien.commit()
        await self.thong_bao.send_email(
            user_id=user.id, email=user.email, event_type="PASSWORD_RESET_REQUESTED", subject="Đặt lại mật khẩu",
            body=(f"Mã đặt lại mật khẩu cho tài khoản {user.username}:\n\n{token}\n\n"
                  f"Mã có hiệu lực {self.cau_hinh.password_reset_ttl_minutes} phút và chỉ dùng một lần. Gửi mã cùng mật khẩu "
                  "mới tới POST /api/v1/auth/reset-password. Nếu bạn không yêu cầu, hãy bỏ qua email này."),
        )
