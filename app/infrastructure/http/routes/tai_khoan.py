from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.di.ket_noi import KetNoi
from app.infrastructure.http.phu_thuoc import get_current_user, get_db, require_roles
from app.domain.loi import AppError
from app.domain.models.nguoi_dung import UserRow
from app.application.schemas.tai_khoan import AccountResponse, BalanceResponse, StatementResponse
from app.infrastructure.http.phan_hoi_tep import tra_tep


router = APIRouter(prefix="/accounts", tags=["Accounts"])


@router.get("", response_model=list[AccountResponse])
async def list_accounts(
    user: UserRow = Depends(require_roles("CUSTOMER")), session: AsyncSession = Depends(get_db)
) -> list[AccountResponse]:
    return await KetNoi(session).liet_ke_tai_khoan().thuc_hien(user.id)


@router.get("/{account_id}", response_model=AccountResponse)
async def get_account(
    account_id: int, user: UserRow = Depends(get_current_user), session: AsyncSession = Depends(get_db)
) -> AccountResponse:
    return await KetNoi(session).xem_tai_khoan().thuc_hien(account_id, user)


@router.get("/{account_id}/balance", response_model=BalanceResponse)
async def get_balance(
    account_id: int, user: UserRow = Depends(get_current_user), session: AsyncSession = Depends(get_db)
) -> BalanceResponse:
    account = await KetNoi(session).xem_tai_khoan().thuc_hien(account_id, user)
    return BalanceResponse(account_number=account.account_number, balance=account.balance, currency=account.currency)


@router.get("/{account_id}/statement", response_model=StatementResponse)
async def statement(
    account_id: int,
    from_date: datetime = Query(default_factory=lambda: datetime.now(UTC) - timedelta(days=30)),
    to_date: datetime = Query(default_factory=lambda: datetime.now(UTC)),
    user: UserRow = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> StatementResponse:
    try:
        return await KetNoi(session).xem_sao_ke().thuc_hien(account_id, user, from_date, to_date)
    except ValueError as exc:
        raise AppError("INVALID_DATE_RANGE", str(exc), 422) from exc


@router.get(
    "/{account_id}/statement/export",
    response_class=Response,
    responses={200: {"content": {"text/html": {}, "application/pdf": {}, "text/csv": {},
                                 "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {}},
                     "description": "Statement document"}},
)
async def export_statement(
    account_id: int,
    from_date: datetime = Query(default_factory=lambda: datetime.now(UTC) - timedelta(days=30)),
    to_date: datetime = Query(default_factory=lambda: datetime.now(UTC)),
    format: Literal["html", "pdf", "csv", "xlsx"] = Query("pdf"),
    user: UserRow = Depends(require_roles("CUSTOMER")),
    session: AsyncSession = Depends(get_db),
) -> Response:
    """Download the owner's statement as HTML, PDF (Vietnamese font), CSV (UTF-8 BOM) or XLSX."""
    try:
        document = await KetNoi(session).xuat_sao_ke().thuc_hien(user, account_id, from_date, to_date, format)
    except ValueError as exc:
        raise AppError("INVALID_DATE_RANGE", str(exc), 422) from exc
    return tra_tep(document)
