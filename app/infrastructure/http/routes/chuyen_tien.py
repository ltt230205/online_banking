from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.di.ket_noi import KetNoi
from app.infrastructure.http.phu_thuoc import get_db, require_roles
from app.application.services.otp import otp_cho_moi_truong_phat_trien
from app.config import settings
from app.infrastructure.http.rate_limit import OTP_VERIFY_LIMIT, limiter
from app.domain.models.nguoi_dung import UserRow
from app.application.schemas.giao_dich import OtpVerifyRequest, PendingActionResponse, TransactionResponse, TransferRequest


router = APIRouter(prefix="/transfers", tags=["Transfers"])


@router.post("", response_model=PendingActionResponse, status_code=201)
async def create_transfer(
    data: TransferRequest,
    user: UserRow = Depends(require_roles("CUSTOMER")),
    session: AsyncSession = Depends(get_db),
) -> PendingActionResponse:
    transaction, code = await KetNoi(session).tao_chuyen_tien().thuc_hien(user, data)
    return PendingActionResponse(
        transaction_id=transaction.id,
        status=transaction.status,
        message="OTP has been sent",
        development_otp=otp_cho_moi_truong_phat_trien(code, settings.app_env),
    )


@router.post("/{transaction_id}/verify-otp", response_model=TransactionResponse)
@limiter.limit(OTP_VERIFY_LIMIT)
async def verify_transfer(
    request: Request,
    transaction_id: int,
    data: OtpVerifyRequest,
    user: UserRow = Depends(require_roles("CUSTOMER")),
    session: AsyncSession = Depends(get_db),
) -> TransactionResponse:
    return await KetNoi(session).xac_nhan_chuyen_tien().thuc_hien(user, transaction_id, data.otp)
