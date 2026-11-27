from app.application.services.transaction_statistics import ThongKeGiaoDich
from app.domain.models.report import StaffDashboardRow
from app.domain.ports.repositories import KhoBaoCao


class BangDieuKhienNhanVien:
    def __init__(self, thong_ke: ThongKeGiaoDich, reports: KhoBaoCao) -> None:
        self.thong_ke = thong_ke
        self.reports = reports

    async def thuc_hien(self) -> StaffDashboardRow:
        return StaffDashboardRow(
            summary=await self.thong_ke.lay(), breakdown=await self.reports.admin_breakdown(),
            monthly=await self.reports.admin_monthly(12), pending_kyc_count=await self.reports.pending_kyc_count(),
        )
