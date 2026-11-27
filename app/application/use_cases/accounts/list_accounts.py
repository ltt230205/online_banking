from app.application.services.current_customer import HoSoKhachHang
from app.domain.models.account import AccountRow
from app.domain.ports.repositories import KhoTaiKhoan


class LietKeTaiKhoan:
    """Tài khoản của khách hàng đang đăng nhập."""

    def __init__(self, accounts: KhoTaiKhoan, ho_so: HoSoKhachHang) -> None:
        self.accounts = accounts
        self.ho_so = ho_so

    async def thuc_hien(self, user_id: int) -> list[AccountRow]:
        return await self.accounts.list_for_customer((await self.ho_so.lay(user_id)).id)
