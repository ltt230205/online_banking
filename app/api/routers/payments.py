from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db, require_roles
from app.core.rate_limit import OTP_VERIFY_LIMIT, limiter
from app.repositories.rows import UserRow
from app.schemas.payment import PaymentRequest, PaymentResult
from app.schemas.transaction import OtpVerifyRequest, PendingActionResponse
from app.services.document_service import DocumentService
from app.services.payment_service import PaymentService


router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post("", response_model=PendingActionResponse, status_code=201)
async def create_payment(
    data: PaymentRequest,
    user: UserRow = Depends(require_roles("CUSTOMER")),
    session: AsyncSession = Depends(get_db),
) -> PendingActionResponse:
    service = PaymentService(session)
    payment, code = await service.create(user, data.invoice_id, data.account_id)
    return PendingActionResponse(
        payment_id=payment.id,
        status=payment.status,
        message="OTP has been sent",
        development_otp=service.expose_otp(code),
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
    payment = await PaymentService(session).verify_and_execute(user, payment_id, data.otp)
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
    return (await DocumentService(session).receipt(user, payment_id)).response()
