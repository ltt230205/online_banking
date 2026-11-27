from app.application.schemas.xac_thuc import EmployeeCreateRequest
from app.application.services.nhat_ky import GhiNhatKy
from app.domain.loi import LoiTrungDuLieu, conflict
from app.domain.models.nguoi_dung import UserRow
from app.domain.ports.bao_mat import BamMatKhau
from app.domain.ports.chung import PhienGiaoDich
from app.domain.ports.kho_du_lieu import KhoNguoiDung


class TaoNhanVien:
    def __init__(self, phien: PhienGiaoDich, users: KhoNguoiDung, mat_khau: BamMatKhau, nhat_ky: GhiNhatKy) -> None:
        self.phien = phien
        self.users = users
        self.mat_khau = mat_khau
        self.nhat_ky = nhat_ky

    async def thuc_hien(self, data: EmployeeCreateRequest, actor_id: int) -> UserRow:
        if await self.users.find_duplicate(data.username, data.email):
            raise conflict("USER_ALREADY_EXISTS", "Username or email already exists")
        try:
            role = await self.users.get_role("EMPLOYEE")
            user = await self.users.create(role.id, data.username, str(data.email), self.mat_khau.hash_password(data.password))
            await self.nhat_ky.ghi(user_id=actor_id, action="EMPLOYEE_CREATED", resource_type="users", resource_id=user.id)
            await self.phien.commit()
        except LoiTrungDuLieu as exc:
            await self.phien.rollback()
            raise conflict("USER_ALREADY_EXISTS", "Username or email already exists") from exc
        return user
