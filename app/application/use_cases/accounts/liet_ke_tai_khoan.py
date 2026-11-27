from app.application.services.khach_hang_hien_tai import HoSoKhachHang
from app.domain.models.tai_khoan import AccountRow
from app.domain.ports.kho_du_lieu import KhoTaiKhoan


class LietKeTaiKhoan:
    """Tài khoản của khách hàng đang đăng nhập."""

    def __init__(self, accounts: KhoTaiKhoan, ho_so: HoSoKhachHang) -> None:
        self.accounts = accounts
        self.ho_so = ho_so

    async def thuc_hien(self, user_id: int) -> list[AccountRow]:
        return await self.accounts.list_for_customer((await self.ho_so.lay(user_id)).id)
