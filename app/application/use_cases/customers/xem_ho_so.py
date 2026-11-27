from app.application.services.khach_hang_hien_tai import HoSoKhachHang
from app.domain.models.khach_hang import CustomerRow


class XemHoSo:
    def __init__(self, ho_so: HoSoKhachHang) -> None:
        self.ho_so = ho_so

    async def thuc_hien(self, user_id: int) -> CustomerRow:
        return await self.ho_so.lay(user_id)
