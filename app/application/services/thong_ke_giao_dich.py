from app.application.services.bo_dem_bao_cao import ADMIN_REPORT_TTL_SECONDS, admin_report_key
from app.domain.models.bao_cao import AdminTransactionReportRow
from app.domain.ports.dich_vu_ngoai import BoNhoDem
from app.domain.ports.kho_du_lieu import KhoBaoCao


class ThongKeGiaoDich:
    """Tổng hợp giao dịch toàn hệ thống (cache ngắn hạn)."""

    def __init__(self, reports: KhoBaoCao, cache: BoNhoDem) -> None:
        self.reports = reports
        self.cache = cache

    async def lay(self) -> AdminTransactionReportRow:
        return await self.cache.remember_row(
            admin_report_key(self.cache), ADMIN_REPORT_TTL_SECONDS, AdminTransactionReportRow,
            self.reports.admin_transactions,
        )
