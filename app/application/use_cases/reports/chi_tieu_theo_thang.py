from app.application.services.bo_dem_bao_cao import CUSTOMER_REPORT_TTL_SECONDS, customer_report_key
from app.application.services.khach_hang_hien_tai import HoSoKhachHang
from app.domain.models.bao_cao import MonthlyExpenseRow
from app.domain.ports.dich_vu_ngoai import BoNhoDem
from app.domain.ports.kho_du_lieu import KhoBaoCao


class ChiTieuTheoThang:
    def __init__(self, ho_so: HoSoKhachHang, reports: KhoBaoCao, cache: BoNhoDem) -> None:
        self.ho_so = ho_so
        self.reports = reports
        self.cache = cache

    async def thuc_hien(self, user_id: int) -> list[MonthlyExpenseRow]:
        customer_id = (await self.ho_so.lay(user_id)).id
        return await self.cache.remember_rows(
            customer_report_key(self.cache, customer_id, "monthly-expenses"), CUSTOMER_REPORT_TTL_SECONDS,
            MonthlyExpenseRow, lambda: self.reports.monthly_expenses(customer_id),
        )
