from sqlalchemy.ext.asyncio import AsyncSession

from app.common.db import query, query_one
from app.repositories.rows import AdminTransactionReportRow, CategoryExpenseRow, MonthlyExpenseRow, SummaryRow


class ReportRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session


    async def summary(self, customer_id: int) -> SummaryRow:
        return await query_one(self.session, "SELECT * FROM fn_report_summary(:id)", {"id": customer_id}, SummaryRow)

    async def expenses_by_category(self, customer_id: int) -> list[CategoryExpenseRow]:
        return await query(self.session, "SELECT * FROM fn_report_expenses_by_category(:id)", {"id": customer_id}, CategoryExpenseRow)

    async def monthly_expenses(self, customer_id: int) -> list[MonthlyExpenseRow]:
        return await query(self.session, "SELECT * FROM fn_report_monthly_expenses(:id)", {"id": customer_id}, MonthlyExpenseRow)

    async def admin_transactions(self) -> AdminTransactionReportRow:
        return await query_one(self.session, "SELECT * FROM fn_report_admin_transactions()", {}, AdminTransactionReportRow)
