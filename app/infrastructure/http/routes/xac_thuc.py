from fastapi import APIRouter, Depends, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.di.ket_noi import KetNoi
from app.infrastructure.http.phu_thuoc import get_current_user, get_db
from app.config import settings
from app.domain.loi import AppError
from app.infrastructure.http.rate_limit import (
    CHANGE_PASSWORD_LIMIT, FORGOT_PASSWORD_LIMIT, LOGIN_LIMIT, OTP_VERIFY_LIMIT, RESET_PASSWORD_LIMIT, limiter,
)
from app.domain.models.nguoi_dung import UserRow
from app.application.schemas.xac_thuc import (
    ChangePasswordRequest, ForgotPasswordRequest, LoginRequest, MessageResponse, RegisterRequest, RegisterResponse,
    ResetPasswordRequest, SessionUserResponse, TokenResponse, TwoFactorLoginRequest, TwoFactorStatus,
    TwoFactorUpdateRequest,
)
from app.application.services.phien_dang_nhap import LoginResult


router = APIRouter(prefix="/auth", tags=["Authentication"])
FORGOT_PASSWORD_MESSAGE = "If the e-mail belongs to an active account, a reset code has been sent"


def token_response(result: LoginResult) -> TokenResponse:
    if result.access_token:
        return TokenResponse(access_token=result.access_token)
    return TokenResponse(
        access_token=None, two_factor_required=True, challenge_id=result.challenge_id,
        development_otp=result.code if settings.app_env.lower() == "development" else None,
    )


@router.get("/me", response_model=SessionUserResponse)
async def current_session(user: UserRow = Depends(get_current_user)) -> UserRow:
    """Return the authenticated user's current role/status without exposing secrets."""
    return user


@router.post("/register", response_model=RegisterResponse, status_code=201)
async def register(data: RegisterRequest, session: AsyncSession = Depends(get_db)) -> RegisterResponse:
    user, customer = await KetNoi(session).dang_ky().thuc_hien(data)
    return RegisterResponse(
        user_id=user.id,
        customer_id=customer.id,
        username=user.username,
        kyc_status=customer.kyc_status,
    )


login_limit = limiter.shared_limit(LOGIN_LIMIT, scope="login")


@router.post("/login", response_model=TokenResponse)
@login_limit
async def login(request: Request, data: LoginRequest, session: AsyncSession = Depends(get_db)) -> TokenResponse:
    """Returns a token, or — when the user enabled 2FA — `two_factor_required` with a `challenge_id` (OTP sent)."""
    return token_response(await KetNoi(session).dang_nhap().thuc_hien(data))


@router.post("/token", response_model=TokenResponse, include_in_schema=False)
@login_limit
async def oauth2_token(
    request: Request, form: OAuth2PasswordRequestForm = Depends(), session: AsyncSession = Depends(get_db),
) -> TokenResponse:
    result = await KetNoi(session).dang_nhap().thuc_hien(LoginRequest(username=form.username, password=form.password))
    if not result.access_token:
        raise AppError("TWO_FACTOR_REQUIRED", "This account uses 2FA; sign in with POST /api/v1/auth/login", 401)
    return token_response(result)


@router.post("/login/2fa", response_model=TokenResponse)
@limiter.limit(OTP_VERIFY_LIMIT)
async def login_second_factor(request: Request, data: TwoFactorLoginRequest,
                              session: AsyncSession = Depends(get_db)) -> TokenResponse:
    """Exchange the LOGIN_2FA challenge and its 6-digit OTP for an access token."""
    return TokenResponse(access_token=await KetNoi(session).dang_nhap_hai_lop().thuc_hien(data.challenge_id, data.otp))


@router.post("/forgot-password", response_model=MessageResponse)
@limiter.limit(FORGOT_PASSWORD_LIMIT)
async def forgot_password(request: Request, data: ForgotPasswordRequest,
                          session: AsyncSession = Depends(get_db)) -> MessageResponse:
    """Always 200 with the same message, whether or not the e-mail exists."""
    await KetNoi(session).quen_mat_khau().thuc_hien(data.email)
    return MessageResponse(message=FORGOT_PASSWORD_MESSAGE)


@router.post("/reset-password", response_model=MessageResponse)
@limiter.limit(RESET_PASSWORD_LIMIT)
async def reset_password(request: Request, data: ResetPasswordRequest,
                         session: AsyncSession = Depends(get_db)) -> MessageResponse:
    """Set a new password with the e-mailed token (15 minutes, single use). Existing tokens are revoked."""
    await KetNoi(session).dat_lai_mat_khau().thuc_hien(data.token, data.new_password)
    return MessageResponse(message="Password has been reset; sign in with the new password")


@router.post("/change-password", response_model=TokenResponse)
@limiter.limit(CHANGE_PASSWORD_LIMIT)
async def change_password(request: Request, data: ChangePasswordRequest, user: UserRow = Depends(get_current_user),
                          session: AsyncSession = Depends(get_db)) -> TokenResponse:
    """Change the password; other sessions are revoked and a fresh token is returned."""
    token = await KetNoi(session).doi_mat_khau().thuc_hien(user, data.current_password, data.new_password)
    return TokenResponse(access_token=token)


@router.put("/2fa", response_model=TwoFactorStatus)
async def update_two_factor(data: TwoFactorUpdateRequest, user: UserRow = Depends(get_current_user),
                            session: AsyncSession = Depends(get_db)) -> TwoFactorStatus:
    """Turn the login OTP on or off for the current user (password required)."""
    return TwoFactorStatus(two_factor_enabled=await KetNoi(session).cai_dat_hai_lop().thuc_hien(user, data.enabled, data.password))
