from app.application.services.current_customer import HoSoKhachHang
from app.domain.models.customer import CustomerRow


class XemHoSo:
    def __init__(self, ho_so: HoSoKhachHang) -> None:
        self.ho_so = ho_so

    async def thuc_hien(self, user_id: int) -> CustomerRow:
        return await self.ho_so.lay(user_id)
