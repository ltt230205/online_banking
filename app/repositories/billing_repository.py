from datetime import datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.db import query, query_one, scalar
from app.repositories.rows import InvoiceRow, PaymentRow


class BillingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session


    async def list_invoices(self, customer_id: int) -> list[InvoiceRow]:
        return await query(self.session, "SELECT * FROM fn_invoice_list(:id)", {"id": customer_id}, InvoiceRow)

    async def get_invoice(self, invoice_id: int, *, lock: bool = False) -> InvoiceRow | None:
        sql = "SELECT * FROM fn_invoice_get_for_update(:id)" if lock else "SELECT * FROM fn_invoice_get(:id)"
        return await query_one(self.session, sql, {"id": invoice_id}, InvoiceRow)

    async def get_payment(self, payment_id: int, *, lock: bool = False) -> PaymentRow | None:
        sql = "SELECT * FROM fn_payment_get_for_update(:id)" if lock else "SELECT * FROM fn_payment_get(:id)"
        return await query_one(self.session, sql, {"id": payment_id}, PaymentRow)

    async def create_payment(self, invoice_id: int, account_id: int, transaction_id: int, amount: Decimal, code: str) -> PaymentRow:
        return await query_one(
            self.session, "SELECT * FROM fn_payment_create(:code, :invoice_id, :account_id, :tx, :amount)",
            {"code": code, "invoice_id": invoice_id, "account_id": account_id, "tx": transaction_id, "amount": amount},
            PaymentRow,
        )

    async def complete_payment(self, payment_id: int, at: datetime) -> PaymentRow:
        return await query_one(self.session, "SELECT * FROM fn_payment_complete(:id, :at)", {"id": payment_id, "at": at}, PaymentRow)

    async def mark_invoice_paid(self, invoice: InvoiceRow, at: datetime) -> bool:
        version = await scalar(
            self.session, "SELECT fn_invoice_mark_paid(:id, :version, :at)",
            {"id": invoice.id, "version": invoice.version, "at": at},
        )
        return version is not None
