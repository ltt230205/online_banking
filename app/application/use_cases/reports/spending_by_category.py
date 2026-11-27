from app.application.services.report_cache import CUSTOMER_REPORT_TTL_SECONDS, customer_report_key
from app.application.services.current_customer import HoSoKhachHang
from app.domain.models.report import CategoryExpenseRow
from app.domain.ports.external_services import BoNhoDem
from app.domain.ports.repositories import KhoBaoCao


class ChiTieuTheoLoai:
    def __init__(self, ho_so: HoSoKhachHang, reports: KhoBaoCao, cache: BoNhoDem) -> None:
        self.ho_so = ho_so
        self.reports = reports
        self.cache = cache

    async def thuc_hien(self, user_id: int) -> list[CategoryExpenseRow]:
        customer_id = (await self.ho_so.lay(user_id)).id
        return await self.cache.remember_rows(
            customer_report_key(self.cache, customer_id, "expenses-by-category"), CUSTOMER_REPORT_TTL_SECONDS,
            CategoryExpenseRow, lambda: self.reports.expenses_by_category(customer_id),
        )
