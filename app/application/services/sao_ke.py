from datetime import UTC, datetime
from decimal import Decimal

from app.application.schemas.tai_khoan import StatementEntry, StatementResponse
from app.application.services.quyen_tai_khoan import QuyenTaiKhoan
from app.domain.models.nguoi_dung import UserRow
from app.domain.ports.kho_du_lieu import KhoTaiKhoan


class LapSaoKe:
    def __init__(self, accounts: KhoTaiKhoan, quyen: QuyenTaiKhoan) -> None:
        self.accounts = accounts
        self.quyen = quyen

    async def lap(self, account_id: int, user: UserRow, from_date: datetime, to_date: datetime) -> StatementResponse:
        if from_date >= to_date:
            raise ValueError("from_date must be before to_date")
        account = await self.quyen.lay_theo_quyen(account_id, user)
        rows = await self.accounts.statement_rows(account.id, from_date, to_date)
        if rows:
            opening = rows[0].balance_before
            closing = rows[-1].balance_after
        else:
            previous = await self.accounts.previous_entry(account.id, from_date)
            if previous:
                opening = previous.balance_after
            else:
                # No earlier entry: the balance then is what the first later entry started from.
                following = await self.accounts.next_entry(account.id, to_date)
                opening = following.balance_before if following else account.balance
            closing = opening
        entries = [
            StatementEntry(
                date=row.created_at, transaction_code=row.transaction_code, description=row.description,
                debit=row.amount if row.entry_type == "DEBIT" else Decimal("0"),
                credit=row.amount if row.entry_type == "CREDIT" else Decimal("0"), balance=row.balance_after,
            ) for row in rows
        ]
        return StatementResponse(
            account_number=account.account_number, customer_name=account.customer_name or "",
            from_date=from_date.astimezone(UTC), to_date=to_date.astimezone(UTC),
            opening_balance=opening, closing_balance=closing, transactions=entries,
        )
