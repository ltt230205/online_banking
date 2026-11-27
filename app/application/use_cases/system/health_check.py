from app.domain.ports.repositories import KhoHeThong


class KiemTraSucKhoe:
    def __init__(self, he_thong: KhoHeThong) -> None:
        self.he_thong = he_thong

    async def thuc_hien(self) -> bool:
        return await self.he_thong.database_is_available()
