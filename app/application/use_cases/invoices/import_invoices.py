from pydantic import ValidationError

from app.application.schemas.invoice import InvoiceCreateRequest, InvoiceImportResult, InvoiceImportRow
from app.application.services.invoice_creation import ghi_hoa_don, xoa_cache_danh_muc
from app.application.services.audit_log import GhiNhatKy
from app.domain.errors import AppError
from app.domain.policies.invoice_import import IMPORT_MAX_BYTES
from app.domain.ports.common import PhienGiaoDich
from app.domain.ports.external_services import BoNhoDem, DocFileNhap
from app.domain.ports.repositories import KhoHoaDon, KhoKhachHang


class NhapHoaDon:
    """Staff-side CSV/XLSX batch validated row by row.

    Import semantics (approved): valid rows are saved, invalid rows are reported with their
    row number and reasons; ``dry_run`` validates everything and saves nothing.
    """

    def __init__(self, phien: PhienGiaoDich, customers: KhoKhachHang, billing: KhoHoaDon, nhat_ky: GhiNhatKy,
                 cache: BoNhoDem, doc_file: DocFileNhap) -> None:
        self.phien = phien
        self.customers = customers
        self.billing = billing
        self.nhat_ky = nhat_ky
        self.cache = cache
        self.doc_file = doc_file

    async def thuc_hien(self, content: bytes, file_name: str, dry_run: bool, actor_id: int) -> InvoiceImportResult:
        if len(content) > IMPORT_MAX_BYTES:
            raise AppError("FILE_TOO_LARGE", f"File must be at most {IMPORT_MAX_BYTES // 1024 // 1024} MB", 413)
        records = self.doc_file(content, file_name)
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
                invoice_id = (await ghi_hoa_don(self.billing, customers[data.customer_code].id, data.invoice_code, data)).id
            results.append(InvoiceImportRow(row=row_number, invoice_code=data.invoice_code,
                                            status="VALID" if dry_run else "CREATED", invoice_id=invoice_id))
        results.sort(key=lambda r: r.row)
        summary = InvoiceImportResult(
            dry_run=dry_run, file_name=file_name, total_rows=len(records), valid_rows=len(accepted),
            created=0 if dry_run else len(accepted), failed=len(records) - len(accepted), rows=results,
        )
        await self.nhat_ky.ghi(
            user_id=actor_id, action="INVOICE_IMPORT_DRY_RUN" if dry_run else "INVOICE_IMPORTED",
            resource_type="invoices", resource_id=None,
            after={"file_name": file_name, "total_rows": summary.total_rows, "created": summary.created, "failed": summary.failed},
        )
        await self.phien.commit()
        if summary.created:
            await xoa_cache_danh_muc(self.cache)
        return summary


def _describe(error: dict) -> str:
    field = ".".join(str(part) for part in error.get("loc", ())) or "row"
    return f"{field}: {error.get('msg', 'invalid')}"
