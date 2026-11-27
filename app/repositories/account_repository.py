from datetime import datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.db import execute, query, query_one, scalar
from app.repositories.rows import AccountRow, StatementRow


class AccountRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session


    async def list_for_customer(self, customer_id: int) -> list[AccountRow]:
        return await query(self.session, "SELECT * FROM fn_account_list_for_customer(:id)", {"id": customer_id}, AccountRow)

    async def list_all(self, offset: int, limit: int) -> list[AccountRow]:
        return await query(self.session, "SELECT * FROM fn_account_list(:offset, :limit)", {"offset": offset, "limit": limit}, AccountRow)

    async def get(self, account_id: int) -> AccountRow | None:
        return await query_one(self.session, "SELECT * FROM fn_account_get(:id)", {"id": account_id}, AccountRow)

    async def get_by_number(self, number: str) -> AccountRow | None:
        return await query_one(self.session, "SELECT * FROM fn_account_get_by_number(:number)", {"number": number}, AccountRow)

    async def lock_accounts(self, account_ids: list[int]) -> dict[int, AccountRow]:
        rows = await query(self.session, "SELECT * FROM fn_account_lock(:ids)", {"ids": sorted(set(account_ids))}, AccountRow)
        return {row.id: row for row in rows}

    async def set_balance(self, account: AccountRow, balance: Decimal) -> bool:
        version = await scalar(
            self.session, "SELECT fn_account_set_balance(:id, :version, :balance)",
            {"id": account.id, "version": account.version, "balance": balance},
        )
        return version is not None

    async def add_entry(self, transaction_id: int, account_id: int, entry_type: str, amount: Decimal, before: Decimal, after: Decimal) -> None:
        await execute(
            self.session, "CALL sp_entry_add(:tx, :account, :kind, :amount, :before, :after)",
            {"tx": transaction_id, "account": account_id, "kind": entry_type, "amount": amount, "before": before, "after": after},
        )

    async def statement_rows(self, account_id: int, from_date: datetime, to_date: datetime) -> list[StatementRow]:
        return await query(
            self.session, "SELECT * FROM fn_statement_rows(:id, :from_date, :to_date)",
            {"id": account_id, "from_date": from_date, "to_date": to_date}, StatementRow,
        )

    async def previous_entry(self, account_id: int, from_date: datetime) -> StatementRow | None:
        return await query_one(
            self.session, "SELECT * FROM fn_statement_previous_entry(:id, :from_date)",
            {"id": account_id, "from_date": from_date}, StatementRow,
        )
