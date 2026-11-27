import csv
from datetime import date, datetime
from decimal import Decimal
import io
import itertools
import secrets

from openpyxl import load_workbook
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.cache import cache
from app.core.exceptions import AppError, conflict, forbidden, not_found
from app.repositories.billing_repository import BillingRepository
from app.repositories.customer_repository import CustomerRepository
from app.repositories.rows import InvoiceRow, UserRow
from app.schemas.invoice import InvoiceCreateRequest, InvoiceImportResult, InvoiceImportRow
from app.services.audit_service import add_audit


class InvoiceService:
    def __init__(self, session: AsyncSession) -> None:
        self.customers = CustomerRepository(session)
        self.billing = BillingRepository(session)

    async def _customer(self, user_id: int):
        customer = await self.customers.get_by_user_id(user_id)
        if customer is None:
            raise not_found("CUSTOMER_NOT_FOUND", "Customer profile not found")
        return customer

    async def list(self, user: UserRow, *, page: int = 1, page_size: int = 20, status: str | None = None,
                   q: str | None = None, sort: str | None = None) -> tuple[list[InvoiceRow], int]:
        customer = await self._customer(user.id)
        return await self.billing.list_invoices(customer.id, (page - 1) * page_size, page_size, status, q, sort)

    async def get(self, user: UserRow, invoice_id: int) -> InvoiceRow:
        customer = await self._customer(user.id)
        invoice = await self.billing.get_invoice(invoice_id)
        if invoice is None:
            raise not_found("INVOICE_NOT_FOUND", "Invoice not found")
        if invoice.customer_id != customer.id:
            raise forbidden()
        return invoice


IMPORT_MAX_BYTES = 2 * 1024 * 1024
IMPORT_MAX_ROWS = 5000
IMPORT_COLUMNS = ("customer_code", "invoice_code", "provider_code", "service_type", "customer_reference",
                  "billing_period", "amount", "due_date")
REQUIRED_COLUMNS = frozenset(IMPORT_COLUMNS) - {"billing_period"}
CATALOG_KEY_PARTS = ("catalog", "v1")


class AdminInvoiceService:
    """Staff-side invoice creation: one invoice, or a CSV/XLSX batch validated row by row.

    Import semantics (approved): valid rows are saved, invalid rows are reported with their
    row number and reasons; ``dry_run`` validates everything and saves nothing.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.customers = CustomerRepository(session)
        self.billing = BillingRepository(session)

    async def create(self, data: InvoiceCreateRequest, actor_id: int) -> InvoiceRow:
        customer = (await self.customers.get_by_codes([data.customer_code])).get(data.customer_code)
        if customer is None:
            raise not_found("CUSTOMER_NOT_FOUND", "Customer not found")
        code = data.invoice_code or f"INV-{data.due_date:%Y%m}-{secrets.token_hex(5).upper()}"
        if await self.billing.existing_invoice_codes([code]):
            raise conflict("INVOICE_CODE_EXISTS", "Invoice code already exists")
        invoice = await self._insert(customer.id, code, data)
        await add_audit(self.session, user_id=actor_id, action="INVOICE_CREATED", resource_type="invoices",
                        resource_id=invoice.id, after={"invoice_code": code, "amount": str(data.amount)})
        await self.session.commit()
        await cache.delete(cache.key(*CATALOG_KEY_PARTS))  # the provider list may change
        return invoice

    async def import_file(self, content: bytes, file_name: str, dry_run: bool, actor_id: int) -> InvoiceImportResult:
        if len(content) > IMPORT_MAX_BYTES:
            raise AppError("FILE_TOO_LARGE", f"File must be at most {IMPORT_MAX_BYTES // 1024 // 1024} MB", 413)
        records = read_import_rows(content, file_name)
        results: list[InvoiceImportRow] = []
        parsed: list[tuple[int, InvoiceCreateRequest]] = []
        for row_number, record in records:
            try:
                data = InvoiceCreateRequest.model_validate(record)
            except ValidationError as exc:
                results.append(InvoiceImportRow(row=row_number, invoice_code=record.get("invoice_code"), status="ERROR",
                                                errors=[_describe(error) for error in exc.errors()]))
                continue
            if not data.invoice_code:
                results.append(InvoiceImportRow(row=row_number, invoice_code=None, status="ERROR",
                                                errors=["invoice_code: bắt buộc khi nhập file"]))
                continue
            parsed.append((row_number, data))

        customers = await self.customers.get_by_codes(sorted({d.customer_code for _, d in parsed}))
        existing = await self.billing.existing_invoice_codes(sorted({d.invoice_code for _, d in parsed}))
        seen: set[str] = set()
        accepted: list[tuple[int, InvoiceCreateRequest]] = []
        for row_number, data in parsed:
            errors = []
            if data.customer_code not in customers:
                errors.append(f"customer_code: không tìm thấy khách hàng {data.customer_code}")
            if data.invoice_code in existing:
                errors.append(f"invoice_code: {data.invoice_code} đã tồn tại")
            elif data.invoice_code in seen:
                errors.append(f"invoice_code: {data.invoice_code} bị trùng trong file")
            seen.add(data.invoice_code)
            if errors:
                results.append(InvoiceImportRow(row=row_number, invoice_code=data.invoice_code, status="ERROR", errors=errors))
            else:
                accepted.append((row_number, data))

        for row_number, data in accepted:
            invoice_id = None
            if not dry_run:
                invoice_id = (await self._insert(customers[data.customer_code].id, data.invoice_code, data)).id
            results.append(InvoiceImportRow(row=row_number, invoice_code=data.invoice_code,
                                            status="VALID" if dry_run else "CREATED", invoice_id=invoice_id))
        results.sort(key=lambda r: r.row)
        summary = InvoiceImportResult(
            dry_run=dry_run, file_name=file_name, total_rows=len(records), valid_rows=len(accepted),
            created=0 if dry_run else len(accepted), failed=len(records) - len(accepted), rows=results,
        )
        await add_audit(
            self.session, user_id=actor_id, action="INVOICE_IMPORT_DRY_RUN" if dry_run else "INVOICE_IMPORTED",
            resource_type="invoices", resource_id=None,
            after={"file_name": file_name, "total_rows": summary.total_rows, "created": summary.created, "failed": summary.failed},
        )
        await self.session.commit()
        if summary.created:
            await cache.delete(cache.key(*CATALOG_KEY_PARTS))
        return summary

    async def _insert(self, customer_id: int, code: str, data: InvoiceCreateRequest) -> InvoiceRow:
        return await self.billing.create_invoice(
            customer_id=customer_id, invoice_code=code, provider_code=data.provider_code, service_type=data.service_type,
            customer_reference=data.customer_reference, billing_period=data.billing_period, amount=data.amount,
            currency=data.currency, due_date=data.due_date,
        )


def _describe(error: dict) -> str:
    field = ".".join(str(part) for part in error.get("loc", ())) or "row"
    return f"{field}: {error.get('msg', 'invalid')}"


def _cell(value: object) -> object:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float):
        return format(Decimal(str(value)), "f")
    if isinstance(value, int):
        return str(value)
    text = str(value).strip()
    return text or None


def read_import_rows(content: bytes, file_name: str) -> list[tuple[int, dict]]:
    """Return (row number as shown in the file, {column: value}) for every non-empty data row."""
    suffix = file_name.lower().rsplit(".", 1)[-1] if "." in file_name else ""
    if suffix == "csv":
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise AppError("INVALID_ENCODING", "CSV must be UTF-8 encoded", 422) from exc
        raw_rows = list(itertools.islice(csv.reader(io.StringIO(text)), IMPORT_MAX_ROWS + 2))
    elif suffix == "xlsx":
        try:
            workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        except Exception as exc:  # noqa: BLE001 - corrupt or non-XLSX upload
            raise AppError("INVALID_FILE", "File is not a valid XLSX workbook", 422) from exc
        try:
            sheet = workbook.worksheets[0]
            raw_rows = [list(row) for row in itertools.islice(sheet.iter_rows(values_only=True), IMPORT_MAX_ROWS + 2)]
        finally:
            workbook.close()
    else:
        raise AppError("UNSUPPORTED_FILE", "Upload a .csv or .xlsx file", 422)
    if not raw_rows:
        raise AppError("EMPTY_FILE", "File has no header row", 422)
    header = [str(h).strip().lower() if h is not None else "" for h in raw_rows[0]]
    missing = REQUIRED_COLUMNS - set(header)
    if missing:
        raise AppError("MISSING_COLUMNS", f"Missing columns: {', '.join(sorted(missing))}", 422)
    records: list[tuple[int, dict]] = []
    for row_number, raw in enumerate(raw_rows[1:], start=2):
        values = {name: _cell(raw[i]) if i < len(raw) else None for i, name in enumerate(header) if name in IMPORT_COLUMNS}
        if any(v is not None for v in values.values()):
            records.append((row_number, values))
    if len(records) > IMPORT_MAX_ROWS:
        raise AppError("TOO_MANY_ROWS", f"At most {IMPORT_MAX_ROWS} data rows per file", 422)
    if not records:
        raise AppError("EMPTY_FILE", "File has no data rows", 422)
    return records
