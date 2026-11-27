from app.application.services.current_customer import HoSoKhachHang
from app.domain.errors import forbidden, not_found
from app.domain.models.user import UserRow
from app.domain.models.account import AccountRow
from app.domain.ports.repositories import KhoTaiKhoan


class QuyenTaiKhoan:
    def __init__(self, accounts: KhoTaiKhoan, ho_so: HoSoKhachHang) -> None:
        self.accounts = accounts
        self.ho_so = ho_so

    async def lay_theo_quyen(self, account_id: int, user: UserRow) -> AccountRow:
        """CUSTOMER chỉ đọc được tài khoản của mình; nhân viên đọc được mọi tài khoản."""
        account = await self.accounts.get(account_id)
        if account is None:
            raise not_found("ACCOUNT_NOT_FOUND", "Account not found")
        if user.role_name == "CUSTOMER":
            customer = await self.ho_so.lay(user.id)
            if account.customer_id != customer.id:
                raise forbidden()
        return account
