from app.application.schemas.nguoi_thu_huong import PayeeCreateRequest
from app.application.services.khach_hang_hien_tai import HoSoKhachHang
from app.application.services.nhat_ky import GhiNhatKy
from app.domain.loi import LoiTrungDuLieu, conflict
from app.domain.models.nguoi_dung import UserRow
from app.domain.models.nguoi_thu_huong import PayeeRow
from app.domain.ports.chung import PhienGiaoDich
from app.domain.ports.kho_du_lieu import KhoNguoiThuHuong, KhoTaiKhoan


class ThemNguoiThuHuong:
    def __init__(self, phien: PhienGiaoDich, ho_so: HoSoKhachHang, accounts: KhoTaiKhoan, payees: KhoNguoiThuHuong,
                 nhat_ky: GhiNhatKy) -> None:
        self.phien = phien
        self.ho_so = ho_so
        self.accounts = accounts
        self.payees = payees
        self.nhat_ky = nhat_ky

    async def thuc_hien(self, user: UserRow, data: PayeeCreateRequest) -> PayeeRow:
        customer = await self.ho_so.lay(user.id)
        linked = await self.accounts.get_by_number(data.account_number)
        try:
            payee = await self.payees.create(
                customer.id, data.nickname or data.name, data.account_number, data.name,
                data.bank_name.upper(), linked.id if linked else None,
            )
            await self.nhat_ky.ghi(user_id=user.id, action="PAYEE_CREATED", resource_type="payees", resource_id=payee.id)
            await self.phien.commit()
        except LoiTrungDuLieu as exc:
            await self.phien.rollback()
            raise conflict("PAYEE_ALREADY_EXISTS", "Payee already exists") from exc
        return payee
