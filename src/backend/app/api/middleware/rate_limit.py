"""Per-IP rate limits (slowapi + limits), stored in Redis with an in-memory fallback.

If Redis is unreachable, ``in_memory_fallback_enabled`` keeps limits per process and
``swallow_errors`` prevents a storage error from failing the request.
"""

from fastapi import Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.core.config import settings


LOGIN_LIMIT = "10/minute"          # shared by /auth/login and /auth/token
OTP_VERIFY_LIMIT = "10/minute"     # per verify-otp endpoint
FORGOT_PASSWORD_LIMIT = "3/minute"
RESET_PASSWORD_LIMIT = "5/minute"
CHANGE_PASSWORD_LIMIT = "5/minute"

limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=settings.rate_limit_storage_uri or settings.redis_url,
    storage_options={"socket_connect_timeout": 0.2, "socket_timeout": 0.2},
    in_memory_fallback_enabled=True,
    swallow_errors=True,
    key_prefix=f"{settings.cache_prefix}:rl",
    enabled=settings.rate_limit_enabled,
)


async def rate_limit_exceeded_handler(_: Request, exc: RateLimitExceeded) -> JSONResponse:
    retry_after = 60
    limit = getattr(exc, "limit", None)
    if limit is not None and getattr(limit, "limit", None) is not None:
        retry_after = int(limit.limit.get_expiry())
    return JSONResponse(
        status_code=429,
        content={"success": False, "error": {"code": "RATE_LIMITED", "message": f"Too many requests, limit {exc.detail}"}},
        headers={"Retry-After": str(retry_after)},
    )
