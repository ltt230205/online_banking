from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.di.ket_noi import KetNoi
from app.infrastructure.http.phu_thuoc import get_db, require_roles
from app.domain.models.nguoi_dung import UserRow
from app.application.schemas.chung import Page
from app.application.schemas.hoa_don import InvoiceResponse


router = APIRouter(prefix="/invoices", tags=["Invoices"])


@router.get("", response_model=Page[InvoiceResponse])
async def list_invoices(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: str | None = Query(None, description="UNPAID, PENDING, PAID, OVERDUE, CANCELLED"),
    q: str | None = Query(None, max_length=100, description="Search invoice code, provider, reference, period"),
    sort: str | None = Query(None, description="due_date (default), amount, status, billing_period, invoice_code, provider_code, id"),
    user: UserRow = Depends(require_roles("CUSTOMER")),
    session: AsyncSession = Depends(get_db),
) -> Page[InvoiceResponse]:
    items, total = await KetNoi(session).liet_ke_hoa_don().thuc_hien(user, page=page, page_size=page_size, status=status, q=q, sort=sort)
    return Page(items=items, page=page, page_size=page_size, total=total)


@router.get("/{invoice_id}", response_model=InvoiceResponse)
async def get_invoice(
    invoice_id: int,
    user: UserRow = Depends(require_roles("CUSTOMER")),
    session: AsyncSession = Depends(get_db),
) -> InvoiceResponse:
    return await KetNoi(session).xem_hoa_don().thuc_hien(user, invoice_id)
