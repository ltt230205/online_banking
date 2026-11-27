from typing import Literal

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db, require_roles
from app.repositories.account_repository import AccountRepository
from app.repositories.audit_repository import AuditRepository
from app.repositories.rows import UserRow
from app.repositories.user_repository import UserRepository
from app.schemas.account import AccountResponse
from app.schemas.auth import EmployeeCreateRequest, UserResponse
from app.schemas.common import Page
from app.schemas.customer import CustomerResponse, KycUpdateRequest
from app.schemas.invoice import AdminInvoiceResponse, InvoiceCreateRequest, InvoiceImportResult
from app.schemas.report import AdminTransactionReport
from app.services.auth_service import AuthService
from app.services.customer_service import CustomerService, mask_customer
from app.services.document_service import EXPORT_MAX_ROWS, DocumentService
from app.services.invoice_service import AdminInvoiceService, IMPORT_MAX_BYTES
from app.services.report_service import ReportService


router = APIRouter(prefix="/admin", tags=["Admin"])

SEARCH = Query(None, max_length=100, description="Case-insensitive search text")
FILE_RESPONSES = {200: {"content": {"application/json": {}, "text/csv": {},
                                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {}}}}


@router.get("/customers", response_model=Page[CustomerResponse], responses=FILE_RESPONSES)
async def list_customers(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    kyc_status: str | None = None,
    q: str | None = SEARCH,
    sort: str | None = Query(None, description="id, customer_code, full_name, kyc_status, kyc_verified_at, date_of_birth; prefix - for descending"),
    format: Literal["json", "csv", "xlsx"] = Query("json", description="csv/xlsx export every matching row (max 10,000)"),
    _: UserRow = Depends(require_roles("ADMIN", "EMPLOYEE")),
    session: AsyncSession = Depends(get_db),
):
    """Customers with identity number and phone masked (also in exports)."""
    service = CustomerService(session)
    if format != "json":
        rows, _total = await service.list_for_staff(page=1, page_size=EXPORT_MAX_ROWS + 1, kyc_status=kyc_status, q=q, sort=sort)
        return DocumentService(session).export_customers(rows, format).response()
    items, total = await service.list_for_staff(page=page, page_size=page_size, kyc_status=kyc_status, q=q, sort=sort)
    return Page(items=items, page=page, page_size=page_size, total=total)


@router.put("/customers/{customer_id}/kyc", response_model=CustomerResponse)
async def review_kyc(
    customer_id: int,
    data: KycUpdateRequest,
    user: UserRow = Depends(require_roles("ADMIN", "EMPLOYEE")),
    session: AsyncSession = Depends(get_db),
) -> CustomerResponse:
    return mask_customer(await CustomerService(session).review_kyc(customer_id, data.status, data.rejection_reason, user.id))


@router.get("/users", response_model=Page[UserResponse])
async def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: str | None = SEARCH,
    sort: str | None = Query(None, description="id, username, email, status, role, created_at, last_login_at; prefix - for descending"),
    _: UserRow = Depends(require_roles("ADMIN")),
    session: AsyncSession = Depends(get_db),
) -> Page[UserResponse]:
    items, total = await UserRepository(session).list_users((page - 1) * page_size, page_size, q, sort)
    return Page(items=items, page=page, page_size=page_size, total=total)


@router.get("/accounts", response_model=Page[AccountResponse])
async def list_all_accounts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: str | None = SEARCH,
    sort: str | None = Query(None, description="id, account_number, balance, status, account_type, created_at, customer_name; prefix - for descending"),
    _: UserRow = Depends(require_roles("ADMIN", "EMPLOYEE")),
    session: AsyncSession = Depends(get_db),
) -> Page[AccountResponse]:
    items, total = await AccountRepository(session).list_all((page - 1) * page_size, page_size, q, sort)
    return Page(items=items, page=page, page_size=page_size, total=total)


@router.post("/employees", response_model=UserResponse, status_code=201)
async def create_employee(
    data: EmployeeCreateRequest,
    user: UserRow = Depends(require_roles("ADMIN")),
    session: AsyncSession = Depends(get_db),
) -> UserResponse:
    return await AuthService(session).create_employee(data, user.id)


@router.post("/invoices", response_model=AdminInvoiceResponse, status_code=201)
async def create_invoice(
    data: InvoiceCreateRequest,
    user: UserRow = Depends(require_roles("ADMIN", "EMPLOYEE")),
    session: AsyncSession = Depends(get_db),
) -> AdminInvoiceResponse:
    """Create one UNPAID invoice for a customer (identified by customer_code). invoice_code is generated if omitted."""
    return await AdminInvoiceService(session).create(data, user.id)


@router.post("/invoices/import", response_model=InvoiceImportResult)
async def import_invoices(
    file: UploadFile = File(..., description="CSV (UTF-8) or XLSX, max 2 MB / 5,000 rows; see docs/templates/invoice_import_sample.csv"),
    dry_run: bool = Query(False, description="Validate every row without saving"),
    user: UserRow = Depends(require_roles("ADMIN", "EMPLOYEE")),
    session: AsyncSession = Depends(get_db),
) -> InvoiceImportResult:
    """Validate each row; save the valid ones (unless dry_run) and report errors per row number."""
    content = await file.read(IMPORT_MAX_BYTES + 1)
    return await AdminInvoiceService(session).import_file(content, file.filename or "upload", dry_run, user.id)


@router.get("/reports/transactions", response_model=AdminTransactionReport,
            responses={200: {"content": {"application/json": {}, "application/pdf": {}, "text/csv": {},
                                         "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {}}}})
async def transaction_report(
    format: Literal["json", "pdf", "csv", "xlsx"] = Query("json", description="json (default) or a downloadable file"),
    _: UserRow = Depends(require_roles("ADMIN")), session: AsyncSession = Depends(get_db),
):
    if format != "json":
        return (await DocumentService(session).admin_report(format)).response()
    return await ReportService(session).admin_transactions()


@router.get("/audit-logs")
async def audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _: UserRow = Depends(require_roles("ADMIN")),
    session: AsyncSession = Depends(get_db),
) -> list[dict[str, object]]:
    rows = await AuditRepository(session).list((page - 1) * page_size, page_size)
    return [
        {
            "id": row.id,
            "user_id": row.user_id,
            "action": row.action,
            "resource_type": row.resource_type,
            "resource_id": row.resource_id,
            "created_at": row.created_at,
        }
        for row in rows
    ]
