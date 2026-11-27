from app.domain.models.account import AccountRow
from app.domain.ports.repositories import KhoTaiKhoan


class LietKeTatCaTaiKhoan:
    def __init__(self, accounts: KhoTaiKhoan) -> None:
        self.accounts = accounts

    async def thuc_hien(self, page: int, page_size: int, q: str | None, sort: str | None) -> tuple[list[AccountRow], int]:
        return await self.accounts.list_all((page - 1) * page_size, page_size, q, sort)
