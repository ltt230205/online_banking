from datetime import date, datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.sql import execute, order_clause, query, query_one, scalar, search_clause, update_versioned, where
from app.domain.models.invoice import InvoiceRow, PaymentRow


class BillingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    SORT_COLUMNS = {"id": "id", "due_date": "due_date", "amount": "amount", "status": "status",
                    "billing_period": "billing_period", "invoice_code": "invoice_code", "provider_code": "provider_code"}
    SEARCH_COLUMNS = ("invoice_code", "provider_code", "customer_reference", "billing_period")

    async def list_invoices(self, customer_id: int, offset: int = 0, limit: int = 100, status: str | None = None,
                            q: str | None = None, sort: str | None = None) -> tuple[list[InvoiceRow], int]:
        clause, params = where({"status": status}, {"status": "status"})
        conditions = ["customer_id=:customer_id", "is_deleted=false"] + ([clause.removeprefix(" WHERE ")] if clause else [])
        params["customer_id"] = customer_id
        search, search_params = search_clause(q, self.SEARCH_COLUMNS)
        if search:
            conditions.append(search)
            params.update(search_params)
        filters = " WHERE " + " AND ".join(conditions)
        total = int(await scalar(self.session, "SELECT COUNT(*) FROM invoices" + filters, params) or 0)
        order = order_clause(sort, self.SORT_COLUMNS, "due_date", "id")
        rows = await query(self.session, "SELECT * FROM invoices" + filters + order + " OFFSET :offset LIMIT :limit",
                           {**params, "offset": offset, "limit": limit}, InvoiceRow)
        return rows, total

    async def existing_invoice_codes(self, codes: list[str]) -> set[str]:
        if not codes:
            return set()
        result = await execute(self.session, "SELECT invoice_code FROM invoices WHERE invoice_code = ANY(:codes)", {"codes": codes})
        return {row[0] for row in result}

    async def create_invoice(self, *, customer_id: int, invoice_code: str, provider_code: str, service_type: str,
                             customer_reference: str, billing_period: str | None, amount: Decimal, currency: str,
                             due_date: date) -> InvoiceRow:
        invoice_id = await scalar(
            self.session,
            "INSERT INTO invoices(customer_id, invoice_code, provider_code, service_type, customer_reference, billing_period, "
            "amount, currency, due_date, status) VALUES (:customer_id, :invoice_code, :provider_code, :service_type, "
            ":customer_reference, :billing_period, :amount, :currency, :due_date, 'UNPAID') RETURNING id",
            {"customer_id": customer_id, "invoice_code": invoice_code, "provider_code": provider_code,
             "service_type": service_type, "customer_reference": customer_reference, "billing_period": billing_period,
             "amount": amount, "currency": currency, "due_date": due_date},
        )
        return await self.get_invoice(invoice_id)

    async def get_invoice(self, invoice_id: int, *, lock: bool = False) -> InvoiceRow | None:
        sql = "SELECT * FROM invoices WHERE id=:id AND is_deleted=false" + (" FOR UPDATE" if lock else "")
        return await query_one(self.session, sql, {"id": invoice_id}, InvoiceRow)

    async def get_payment(self, payment_id: int, *, lock: bool = False) -> PaymentRow | None:
        sql = "SELECT * FROM payments WHERE id=:id" + (" FOR UPDATE" if lock else "")
        return await query_one(self.session, sql, {"id": payment_id}, PaymentRow)

    async def create_payment(self, invoice_id: int, account_id: int, transaction_id: int, amount: Decimal, code: str) -> PaymentRow:
        payment_id = await scalar(
            self.session,
            "INSERT INTO payments(payment_code, invoice_id, account_id, transaction_id, amount, fee, status) "
            "VALUES (:code, :invoice_id, :account_id, :tx, :amount, 0, 'PENDING') RETURNING id",
            {"code": code, "invoice_id": invoice_id, "account_id": account_id, "tx": transaction_id, "amount": amount},
        )
        return await self.get_payment(payment_id)

    async def complete_payment(self, payment_id: int, at: datetime) -> PaymentRow:
        await execute(self.session, "UPDATE payments SET status='SUCCESS', completed_at=:at WHERE id=:id", {"id": payment_id, "at": at})
        return await self.get_payment(payment_id)

    async def mark_invoice_paid(self, invoice: InvoiceRow, at: datetime) -> bool:
        return await update_versioned(self.session, "invoices", invoice.id, invoice.version, {"status": "PAID", "paid_at": at}) is not None
