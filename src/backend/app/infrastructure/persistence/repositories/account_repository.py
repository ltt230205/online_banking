from datetime import datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.sql import execute, order_clause, query, query_one, scalar, search_clause, update_versioned
from app.domain.models.account import AccountRow, StatementRow


ACCOUNT_SQL = "SELECT a.*, c.full_name AS customer_name FROM accounts a JOIN customers c ON c.id=a.customer_id"


class AccountRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_for_customer(self, customer_id: int) -> list[AccountRow]:
        return await query(self.session, ACCOUNT_SQL + " WHERE a.customer_id=:id AND a.is_deleted=false ORDER BY a.id", {"id": customer_id}, AccountRow)

    SORT_COLUMNS = {"id": "a.id", "account_number": "a.account_number", "balance": "a.balance", "status": "a.status",
                    "account_type": "a.account_type", "created_at": "a.created_at", "customer_name": "c.full_name"}
    SEARCH_COLUMNS = ("a.account_number", "c.full_name", "c.customer_code")

    async def list_all(self, offset: int, limit: int, q: str | None = None, sort: str | None = None) -> tuple[list[AccountRow], int]:
        search, params = search_clause(q, self.SEARCH_COLUMNS)
        filters = " WHERE a.is_deleted=false" + (" AND " + search if search else "")
        total = int(await scalar(self.session, "SELECT COUNT(*) FROM accounts a JOIN customers c ON c.id=a.customer_id" + filters, params) or 0)
        order = order_clause(sort, self.SORT_COLUMNS, "id", "a.id")
        rows = await query(self.session, ACCOUNT_SQL + filters + order + " OFFSET :offset LIMIT :limit",
                           {**params, "offset": offset, "limit": limit}, AccountRow)
        return rows, total

    async def get(self, account_id: int) -> AccountRow | None:
        return await query_one(self.session, ACCOUNT_SQL + " WHERE a.id=:id AND a.is_deleted=false", {"id": account_id}, AccountRow)

    async def get_by_number(self, number: str) -> AccountRow | None:
        return await query_one(self.session, ACCOUNT_SQL + " WHERE a.account_number=:number AND a.is_deleted=false", {"number": number}, AccountRow)

    async def lock_accounts(self, account_ids: list[int]) -> dict[int, AccountRow]:
        rows = await query(
            self.session,
            ACCOUNT_SQL + " WHERE a.id = ANY(:ids) AND a.is_deleted=false ORDER BY a.id FOR UPDATE OF a",
            {"ids": sorted(set(account_ids))}, AccountRow,
        )
        return {row.id: row for row in rows}

    async def set_balance(self, account: AccountRow, balance: Decimal) -> bool:
        return await update_versioned(self.session, "accounts", account.id, account.version, {"balance": balance}) is not None

    async def add_entry(self, transaction_id: int, account_id: int, entry_type: str, amount: Decimal, before: Decimal, after: Decimal) -> None:
        await execute(
            self.session,
            "INSERT INTO transaction_entries(transaction_id, account_id, entry_type, amount, balance_before, balance_after) "
            "VALUES (:tx, :account, :kind, :amount, :before, :after)",
            {"tx": transaction_id, "account": account_id, "kind": entry_type, "amount": amount, "before": before, "after": after},
        )

    async def statement_rows(self, account_id: int, from_date: datetime, to_date: datetime) -> list[StatementRow]:
        return await query(
            self.session,
            "SELECT e.created_at, t.transaction_code, t.description, e.entry_type, e.amount, e.balance_before, e.balance_after "
            "FROM transaction_entries e JOIN transactions t ON t.id=e.transaction_id "
            "WHERE e.account_id=:id AND e.created_at>=:from_date AND e.created_at<=:to_date AND t.status='SUCCESS' "
            "ORDER BY e.created_at, e.id",
            {"id": account_id, "from_date": from_date, "to_date": to_date}, StatementRow,
        )

    async def previous_entry(self, account_id: int, from_date: datetime) -> StatementRow | None:
        return await query_one(
            self.session,
            "SELECT e.created_at, t.transaction_code, t.description, e.entry_type, e.amount, e.balance_before, e.balance_after "
            "FROM transaction_entries e JOIN transactions t ON t.id=e.transaction_id "
            "WHERE e.account_id=:id AND e.created_at<:from_date AND t.status='SUCCESS' "
            "ORDER BY e.created_at DESC, e.id DESC LIMIT 1",
            {"id": account_id, "from_date": from_date}, StatementRow,
        )

    async def next_entry(self, account_id: int, to_date: datetime) -> StatementRow | None:
        return await query_one(
            self.session,
            "SELECT e.created_at, t.transaction_code, t.description, e.entry_type, e.amount, e.balance_before, e.balance_after "
            "FROM transaction_entries e JOIN transactions t ON t.id=e.transaction_id "
            "WHERE e.account_id=:id AND e.created_at>:to_date AND t.status='SUCCESS' "
            "ORDER BY e.created_at, e.id LIMIT 1",
            {"id": account_id, "to_date": to_date}, StatementRow,
        )
