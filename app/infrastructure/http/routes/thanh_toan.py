from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.di.ket_noi import KetNoi
from app.infrastructure.http.phu_thuoc import get_db, require_roles
from app.application.services.otp import otp_cho_moi_truong_phat_trien
from app.config import settings
from app.infrastructure.http.phan_hoi_tep import tra_tep
from app.infrastructure.http.rate_limit import OTP_VERIFY_LIMIT, limiter
from app.domain.models.nguoi_dung import UserRow
from app.application.schemas.thanh_toan import PaymentRequest, PaymentResult
from app.application.schemas.giao_dich import OtpVerifyRequest, PendingActionResponse


router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post("", response_model=PendingActionResponse, status_code=201)
async def create_payment(
    data: PaymentRequest,
    user: UserRow = Depends(require_roles("CUSTOMER")),
    session: AsyncSession = Depends(get_db),
) -> PendingActionResponse:
    payment, code = await KetNoi(session).tao_thanh_toan().thuc_hien(user, data.invoice_id, data.account_id)
    return PendingActionResponse(
        payment_id=payment.id,
        status=payment.status,
        message="OTP has been sent",
        development_otp=otp_cho_moi_truong_phat_trien(code, settings.app_env),
    )


@router.post("/{payment_id}/verify-otp", response_model=PaymentResult)
@limiter.limit(OTP_VERIFY_LIMIT)
async def verify_payment(
    request: Request,
    payment_id: int,
    data: OtpVerifyRequest,
    user: UserRow = Depends(require_roles("CUSTOMER")),
    session: AsyncSession = Depends(get_db),
) -> PaymentResult:
    payment = await KetNoi(session).xac_nhan_thanh_toan().thuc_hien(user, payment_id, data.otp)
    return PaymentResult(
        payment_id=payment.id,
        transaction_id=payment.transaction_id,
        status=payment.status,
        amount=payment.amount,
    )


@router.get("/{payment_id}/receipt", response_class=Response,
            responses={200: {"content": {"application/pdf": {}}, "description": "PDF receipt"}})
async def payment_receipt(
    payment_id: int,
    user: UserRow = Depends(require_roles("CUSTOMER")),
    session: AsyncSession = Depends(get_db),
) -> Response:
    """PDF receipt for the caller's own successful bill payment."""
    return tra_tep(await KetNoi(session).xuat_bien_lai().thuc_hien(user, payment_id))
