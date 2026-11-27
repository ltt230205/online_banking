from app.application.services.transaction_statistics import ThongKeGiaoDich
from app.domain.models.report import AdminTransactionReportRow


class BaoCaoGiaoDich:
    def __init__(self, thong_ke: ThongKeGiaoDich) -> None:
        self.thong_ke = thong_ke

    async def thuc_hien(self) -> AdminTransactionReportRow:
        return await self.thong_ke.lay()
