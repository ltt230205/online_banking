from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db, require_roles
from app.repositories.rows import UserRow
from app.schemas.common import Page
from app.schemas.invoice import InvoiceResponse
from app.services.invoice_service import InvoiceService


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
    items, total = await InvoiceService(session).list(user, page=page, page_size=page_size, status=status, q=q, sort=sort)
    return Page(items=items, page=page, page_size=page_size, total=total)


@router.get("/{invoice_id}", response_model=InvoiceResponse)
async def get_invoice(
    invoice_id: int,
    user: UserRow = Depends(require_roles("CUSTOMER")),
    session: AsyncSession = Depends(get_db),
) -> InvoiceResponse:
    return await InvoiceService(session).get(user, invoice_id)
