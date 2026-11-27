from sqlalchemy.ext.asyncio import AsyncSession

from app.common.cache import (
    ADMIN_REPORT_TTL_SECONDS, CUSTOMER_REPORT_TTL_SECONDS, admin_report_key, cache, customer_report_key,
)
from app.core.exceptions import not_found
from app.repositories.customer_repository import CustomerRepository
from app.repositories.report_repository import ReportRepository
from app.repositories.rows import AdminTransactionReportRow, CategoryExpenseRow, MonthlyExpenseRow, StaffDashboardRow, SummaryRow


class ReportService:
    """Read-only reports. Results are cached in Redis for a short TTL and dropped after SUCCESS transactions."""

    def __init__(self, session: AsyncSession) -> None:
        self.customers = CustomerRepository(session)
        self.reports = ReportRepository(session)

    async def _customer_id(self, user_id: int) -> int:
        customer = await self.customers.get_by_user_id(user_id)
        if customer is None:
            raise not_found("CUSTOMER_NOT_FOUND", "Customer profile not found")
        return customer.id

    async def summary(self, user_id: int) -> SummaryRow:
        customer_id = await self._customer_id(user_id)
        return await cache.remember_row(
            customer_report_key(customer_id, "summary"), CUSTOMER_REPORT_TTL_SECONDS, SummaryRow,
            lambda: self.reports.summary(customer_id),
        )

    async def expenses_by_category(self, user_id: int) -> list[CategoryExpenseRow]:
        customer_id = await self._customer_id(user_id)
        return await cache.remember_rows(
            customer_report_key(customer_id, "expenses-by-category"), CUSTOMER_REPORT_TTL_SECONDS, CategoryExpenseRow,
            lambda: self.reports.expenses_by_category(customer_id),
        )

    async def monthly_expenses(self, user_id: int) -> list[MonthlyExpenseRow]:
        customer_id = await self._customer_id(user_id)
        return await cache.remember_rows(
            customer_report_key(customer_id, "monthly-expenses"), CUSTOMER_REPORT_TTL_SECONDS, MonthlyExpenseRow,
            lambda: self.reports.monthly_expenses(customer_id),
        )

    async def admin_transactions(self) -> AdminTransactionReportRow:
        return await cache.remember_row(
            admin_report_key(), ADMIN_REPORT_TTL_SECONDS, AdminTransactionReportRow, self.reports.admin_transactions,
        )

    async def staff_dashboard(self) -> StaffDashboardRow:
        return StaffDashboardRow(
            summary=await self.admin_transactions(), breakdown=await self.reports.admin_breakdown(),
            monthly=await self.reports.admin_monthly(12), pending_kyc_count=await self.reports.pending_kyc_count(),
        )
