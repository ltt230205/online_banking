from app.application.services.account_access import QuyenTaiKhoan
from app.domain.models.user import UserRow
from app.domain.models.account import AccountRow


class XemTaiKhoan:
    """Chi tiết và số dư một tài khoản."""

    def __init__(self, quyen: QuyenTaiKhoan) -> None:
        self.quyen = quyen

    async def thuc_hien(self, account_id: int, user: UserRow) -> AccountRow:
        return await self.quyen.lay_theo_quyen(account_id, user)
