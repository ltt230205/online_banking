from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.di.ket_noi import KetNoi
from app.infrastructure.http.phu_thuoc import get_current_user, get_db
from app.domain.models.nguoi_dung import UserRow
from app.application.schemas.giao_dich import TransactionPage
from app.infrastructure.http.phan_hoi_tep import tra_tep


router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.get("", response_model=TransactionPage,
            responses={200: {"content": {"application/json": {}, "text/csv": {},
                                         "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {}}}})
async def list_transactions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    type: str | None = Query(None),
    status: str | None = Query(None),
    from_date: datetime | None = Query(None),
    to_date: datetime | None = Query(None),
    q: str | None = Query(None, max_length=100, description="Search code, description, destination account/name"),
    sort: str | None = Query(None, description="created_at (default -created_at), amount, transaction_type, status, transaction_code, id"),
    format: Literal["json", "csv", "xlsx"] = Query("json", description="csv/xlsx export every matching row (max 10,000)"),
    user: UserRow = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    filters = dict(user=user, transaction_type=type, status=status, from_date=from_date, to_date=to_date, q=q, sort=sort)
    if format != "json":
        document, _total = await KetNoi(session).xuat_giao_dich().thuc_hien(format, **filters)
        return tra_tep(document)
    items, total = await KetNoi(session).liet_ke_giao_dich().thuc_hien(page=page, page_size=page_size, **filters)
    return TransactionPage(items=items, page=page, page_size=page_size, total=total)
