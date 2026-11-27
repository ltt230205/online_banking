from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.sql import query, query_one, scalar
from app.domain.models.report import AdminBreakdownRow, AdminMonthlyRow, AdminTransactionReportRow, CategoryExpenseRow, MonthlyExpenseRow, SummaryRow


class ReportRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def pending_kyc_count(self) -> int:
        return int(await scalar(self.session, "SELECT count(*) FROM customers WHERE kyc_status='PENDING' AND is_deleted=false") or 0)

    async def summary(self, customer_id: int) -> SummaryRow:
        return await query_one(
            self.session,
            "SELECT (SELECT COALESCE(SUM(balance),0) FROM accounts WHERE customer_id=:id AND is_deleted=false) AS total_balance, "
            "COALESCE(SUM(CASE WHEN e.entry_type='CREDIT' THEN e.amount ELSE 0 END),0) AS total_income, "
            "COALESCE(SUM(CASE WHEN e.entry_type='DEBIT' THEN e.amount ELSE 0 END),0) AS total_expense, "
            "COUNT(e.id) AS transaction_count FROM transaction_entries e "
            "JOIN accounts a ON a.id=e.account_id JOIN transactions t ON t.id=e.transaction_id "
            "WHERE a.customer_id=:id AND t.status='SUCCESS'",
            {"id": customer_id}, SummaryRow,
        )

    async def expenses_by_category(self, customer_id: int) -> list[CategoryExpenseRow]:
        return await query(
            self.session,
            "SELECT t.transaction_type AS category, SUM(e.amount) AS amount FROM transactions t "
            "JOIN transaction_entries e ON e.transaction_id=t.id JOIN accounts a ON a.id=e.account_id "
            "WHERE a.customer_id=:id AND e.entry_type='DEBIT' AND t.status='SUCCESS' "
            "GROUP BY t.transaction_type ORDER BY t.transaction_type",
            {"id": customer_id}, CategoryExpenseRow,
        )

    async def monthly_expenses(self, customer_id: int) -> list[MonthlyExpenseRow]:
        return await query(
            self.session,
            "SELECT to_char(e.created_at,'YYYY-MM') AS month, SUM(e.amount) AS amount FROM transaction_entries e "
            "JOIN transactions t ON t.id=e.transaction_id JOIN accounts a ON a.id=e.account_id "
            "WHERE a.customer_id=:id AND e.entry_type='DEBIT' AND t.status='SUCCESS' "
            "GROUP BY to_char(e.created_at,'YYYY-MM') ORDER BY month",
            {"id": customer_id}, MonthlyExpenseRow,
        )

    async def admin_transactions(self) -> AdminTransactionReportRow:
        return await query_one(
            self.session,
            "SELECT COUNT(*) AS total_transactions, COUNT(*) FILTER (WHERE status='SUCCESS') AS successful_transactions, "
            "COUNT(*) FILTER (WHERE status='FAILED') AS failed_transactions, "
            "COALESCE(SUM(amount) FILTER (WHERE status='SUCCESS' AND transaction_type IN "
            "('INTERNAL_TRANSFER','INTERBANK_TRANSFER')),0) AS total_transfer_amount FROM transactions",
            {}, AdminTransactionReportRow,
        )

    async def admin_breakdown(self) -> list[AdminBreakdownRow]:
        return await query(
            self.session,
            "SELECT transaction_type, status, COUNT(*) AS transaction_count, COALESCE(SUM(amount),0) AS total_amount "
            "FROM transactions GROUP BY transaction_type, status ORDER BY transaction_type, status",
            {}, AdminBreakdownRow,
        )

    async def admin_monthly(self, months: int = 12) -> list[AdminMonthlyRow]:
        return await query(
            self.session,
            "SELECT to_char(date_trunc('month', created_at), 'YYYY-MM') AS month, COUNT(*) AS transaction_count, "
            "COALESCE(SUM(amount),0) AS total_amount FROM transactions WHERE status='SUCCESS' "
            "AND created_at >= date_trunc('month', now()) - make_interval(months => :months - 1) "
            "GROUP BY 1 ORDER BY 1",
            {"months": months}, AdminMonthlyRow,
        )
