from fastapi import APIRouter, Depends, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.core.rate_limit import LOGIN_LIMIT, limiter
from app.repositories.rows import UserRow
from app.schemas.auth import LoginRequest, RegisterRequest, RegisterResponse, SessionUserResponse, TokenResponse
from app.services.auth_service import AuthService


router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/me", response_model=SessionUserResponse)
async def current_session(user: UserRow = Depends(get_current_user)) -> UserRow:
    """Return the authenticated user's current role/status without exposing secrets."""
    return user


@router.post("/register", response_model=RegisterResponse, status_code=201)
async def register(data: RegisterRequest, session: AsyncSession = Depends(get_db)) -> RegisterResponse:
    user, customer = await AuthService(session).register(data)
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
    return TokenResponse(access_token=await AuthService(session).login(data))


@router.post("/token", response_model=TokenResponse, include_in_schema=False)
@login_limit
async def oauth2_token(
    request: Request, form: OAuth2PasswordRequestForm = Depends(), session: AsyncSession = Depends(get_db),
) -> TokenResponse:
    return TokenResponse(access_token=await AuthService(session).login(LoginRequest(username=form.username, password=form.password)))
