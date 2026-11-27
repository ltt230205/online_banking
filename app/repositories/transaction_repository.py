from datetime import datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.db import query, query_one, scalar
from app.repositories.rows import TransactionRow


class TransactionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session


    async def get(self, transaction_id: int, *, lock: bool = False) -> TransactionRow | None:
        sql = "SELECT * FROM fn_transaction_get_for_update(:id)" if lock else "SELECT * FROM fn_transaction_get(:id)"
        return await query_one(self.session, sql, {"id": transaction_id}, TransactionRow)

    async def create(self, *, code: str, kind: str, source_id: int, destination_id: int | None, destination_number: str | None,
                     bank_code: str | None, destination_name: str | None, amount: Decimal, currency: str,
                     description: str | None, initiated_by: int) -> TransactionRow:
        return await query_one(
            self.session,
            "SELECT * FROM fn_transaction_create(:code, :kind, :source, :destination, :number, :bank_code, :name, "
            ":amount, :currency, :description, :user)",
            {"code": code, "kind": kind, "source": source_id, "destination": destination_id, "number": destination_number,
             "bank_code": bank_code, "name": destination_name, "amount": amount, "currency": currency,
             "description": description, "user": initiated_by}, TransactionRow,
        )

    async def set_status(self, transaction_id: int, status: str, completed_at: datetime | None = None, failure_reason: str | None = None) -> TransactionRow:
        return await query_one(
            self.session, "SELECT * FROM fn_transaction_set_status(:id, :status, :completed_at, :failure_reason)",
            {"id": transaction_id, "status": status, "completed_at": completed_at, "failure_reason": failure_reason},
            TransactionRow,
        )

    async def list(self, *, customer_id: int | None, page: int, page_size: int, transaction_type: str | None,
                   status: str | None, from_date: datetime | None, to_date: datetime | None) -> tuple[list[TransactionRow], int]:
        filters = {"customer_id": customer_id, "type": transaction_type, "status": status,
                   "from_date": from_date, "to_date": to_date}
        total = int(await scalar(
            self.session, "SELECT fn_transaction_count(:customer_id, :type, :status, :from_date, :to_date)", filters,
        ) or 0)
        items = await query(
            self.session,
            "SELECT * FROM fn_transaction_list(:customer_id, :type, :status, :from_date, :to_date, :offset, :limit)",
            {**filters, "offset": (page - 1) * page_size, "limit": page_size}, TransactionRow,
        )
        return items, total
