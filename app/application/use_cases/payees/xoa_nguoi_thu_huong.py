from app.application.services.khach_hang_hien_tai import HoSoKhachHang
from app.application.services.nhat_ky import GhiNhatKy
from app.domain.loi import forbidden, not_found
from app.domain.models.nguoi_dung import UserRow
from app.domain.ports.chung import PhienGiaoDich
from app.domain.ports.kho_du_lieu import KhoNguoiThuHuong


class XoaNguoiThuHuong:
    def __init__(self, phien: PhienGiaoDich, ho_so: HoSoKhachHang, payees: KhoNguoiThuHuong, nhat_ky: GhiNhatKy) -> None:
        self.phien = phien
        self.ho_so = ho_so
        self.payees = payees
        self.nhat_ky = nhat_ky

    async def thuc_hien(self, user: UserRow, payee_id: int) -> None:
        customer = await self.ho_so.lay(user.id)
        payee = await self.payees.get(payee_id)
        if payee is None:
            raise not_found("PAYEE_NOT_FOUND", "Payee not found")
        if payee.customer_id != customer.id:
            raise forbidden()
        await self.payees.soft_delete(payee_id)
        await self.nhat_ky.ghi(user_id=user.id, action="PAYEE_DELETED", resource_type="payees", resource_id=payee.id)
        await self.phien.commit()
