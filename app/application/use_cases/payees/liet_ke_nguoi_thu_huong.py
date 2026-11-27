from app.application.services.khach_hang_hien_tai import HoSoKhachHang
from app.domain.models.nguoi_dung import UserRow
from app.domain.models.nguoi_thu_huong import PayeeRow
from app.domain.ports.kho_du_lieu import KhoNguoiThuHuong


class LietKeNguoiThuHuong:
    def __init__(self, ho_so: HoSoKhachHang, payees: KhoNguoiThuHuong) -> None:
        self.ho_so = ho_so
        self.payees = payees

    async def thuc_hien(self, user: UserRow) -> list[PayeeRow]:
        return await self.payees.list((await self.ho_so.lay(user.id)).id)
