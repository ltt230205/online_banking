from app.application.services.current_customer import HoSoKhachHang
from app.domain.models.user import UserRow
from app.domain.models.payee import PayeeRow
from app.domain.ports.repositories import KhoNguoiThuHuong


class LietKeNguoiThuHuong:
    def __init__(self, ho_so: HoSoKhachHang, payees: KhoNguoiThuHuong) -> None:
        self.ho_so = ho_so
        self.payees = payees

    async def thuc_hien(self, user: UserRow) -> list[PayeeRow]:
        return await self.payees.list((await self.ho_so.lay(user.id)).id)
