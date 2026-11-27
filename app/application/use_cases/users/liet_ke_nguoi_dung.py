from app.domain.models.nguoi_dung import UserRow
from app.domain.ports.kho_du_lieu import KhoNguoiDung


class LietKeNguoiDung:
    def __init__(self, users: KhoNguoiDung) -> None:
        self.users = users

    async def thuc_hien(self, page: int, page_size: int, q: str | None, sort: str | None) -> tuple[list[UserRow], int]:
        return await self.users.list_users((page - 1) * page_size, page_size, q, sort)
