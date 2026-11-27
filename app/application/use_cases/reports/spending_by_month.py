from app.application.services.report_cache import CUSTOMER_REPORT_TTL_SECONDS, customer_report_key
from app.application.services.current_customer import HoSoKhachHang
from app.domain.models.report import MonthlyExpenseRow
from app.domain.ports.external_services import BoNhoDem
from app.domain.ports.repositories import KhoBaoCao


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
