from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.di.wiring import KetNoi
from app.infrastructure.http.dependencies import get_db, require_roles
from app.domain.models.user import UserRow
from app.application.schemas.payee import PayeeCreateRequest, PayeeResponse


router = APIRouter(prefix="/payees", tags=["Payees"])


@router.get("", response_model=list[PayeeResponse])
async def list_payees(
    user: UserRow = Depends(require_roles("CUSTOMER")), session: AsyncSession = Depends(get_db)
) -> list[PayeeResponse]:
    return await KetNoi(session).liet_ke_nguoi_thu_huong().thuc_hien(user)


@router.post("", response_model=PayeeResponse, status_code=201)
async def create_payee(
    data: PayeeCreateRequest,
    user: UserRow = Depends(require_roles("CUSTOMER")),
    session: AsyncSession = Depends(get_db),
) -> PayeeResponse:
    return await KetNoi(session).them_nguoi_thu_huong().thuc_hien(user, data)


@router.delete("/{payee_id}", status_code=204)
async def delete_payee(
    payee_id: int,
    user: UserRow = Depends(require_roles("CUSTOMER")),
    session: AsyncSession = Depends(get_db),
) -> Response:
    await KetNoi(session).xoa_nguoi_thu_huong().thuc_hien(user, payee_id)
    return Response(status_code=204)
