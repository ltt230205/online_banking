from app.application.services.thong_ke_giao_dich import ThongKeGiaoDich
from app.domain.models.bao_cao import AdminTransactionReportRow


class BaoCaoGiaoDich:
    def __init__(self, thong_ke: ThongKeGiaoDich) -> None:
        self.thong_ke = thong_ke

    async def thuc_hien(self) -> AdminTransactionReportRow:
        return await self.thong_ke.lay()
