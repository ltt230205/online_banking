from app.application.schemas.xac_thuc import RegisterRequest
from app.application.services.nhat_ky import GhiNhatKy
from app.domain.loi import LoiTrungDuLieu, conflict
from app.domain.models.khach_hang import CustomerRow
from app.domain.models.nguoi_dung import UserRow
from app.domain.ports.bao_mat import BamMatKhau
from app.domain.ports.chung import PhienGiaoDich
from app.domain.ports.kho_du_lieu import KhoKhachHang, KhoNguoiDung


class DangKy:
    def __init__(self, phien: PhienGiaoDich, users: KhoNguoiDung, customers: KhoKhachHang, mat_khau: BamMatKhau,
                 nhat_ky: GhiNhatKy) -> None:
        self.phien = phien
        self.users = users
        self.customers = customers
        self.mat_khau = mat_khau
        self.nhat_ky = nhat_ky

    async def thuc_hien(self, data: RegisterRequest) -> tuple[UserRow, CustomerRow]:
        if await self.users.find_duplicate(data.username, data.email):
            raise conflict("USER_ALREADY_EXISTS", "Username or email already exists")
        if await self.customers.identity_exists(data.identity_number):
            raise conflict("IDENTITY_ALREADY_EXISTS", "Identity number already exists")
        try:
            role = await self.users.get_role("CUSTOMER")
            user = await self.users.create(role.id, data.username, str(data.email), self.mat_khau.hash_password(data.password))
            customer = await self.customers.create(
                user.id, await self.customers.next_code(), data.full_name, data.date_of_birth,
                data.identity_number, data.phone, data.address,
            )
            await self.nhat_ky.ghi(user_id=user.id, action="CUSTOMER_CREATED", resource_type="customers", resource_id=customer.id)
            await self.phien.commit()
        except LoiTrungDuLieu as exc:
            await self.phien.rollback()
            raise conflict("DUPLICATE_DATA", "Email, username, phone or identity number already exists") from exc
        return user, customer
