from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse
from slowapi.errors import RateLimitExceeded
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routers import (
    accounts, admin, auth, catalogs, customers, invoices, jobs, notifications, payees, payments, reports, transactions,
    transfers,
)
from app.config import settings
from app.core.exceptions import AppError, register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware, SecurityHeadersMiddleware
from app.core.rate_limit import limiter, rate_limit_exceeded_handler
from app.api.dependencies import get_db
from app.services.system_service import SystemService


configure_logging(settings.log_level)

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Service-oriented backend for the Banking Management System.",
    openapi_tags=[
        {"name": "Authentication"},
        {"name": "Customers"},
        {"name": "Accounts"},
        {"name": "Transfers"},
        {"name": "Transactions"},
        {"name": "Payees"},
        {"name": "Invoices"},
        {"name": "Payments"},
        {"name": "Reports"},
        {"name": "Admin"},
        {"name": "Catalogs"},
        {"name": "Notifications"},
        {"name": "Jobs"},
        {"name": "System"},
    ],
)
register_exception_handlers(app)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
# Starlette runs the last added middleware first: request context → CORS → security headers → app.
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,  # Bearer tokens in the Authorization header; no cookies
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID", "Retry-After"],
    max_age=600,
)
app.add_middleware(RequestContextMiddleware)

app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")

api_prefix = "/api/v1"
for router in (
    auth.router,
    customers.router,
    accounts.router,
    transfers.router,
    transactions.router,
    payees.router,
    invoices.router,
    payments.router,
    reports.router,
    admin.router,
    catalogs.router,
    notifications.router,
    jobs.router,
):
    app.include_router(router, prefix=api_prefix)


@app.get("/", tags=["System"])
def root() -> dict[str, str]:
    return {"message": settings.app_name, "docs": "/docs", "openapi": "/openapi.json"}


@app.get("/health", tags=["System"])
async def health(session: AsyncSession = Depends(get_db)) -> dict[str, str]:
    try:
        if not await SystemService(session).database_is_available():
            raise AppError("DATABASE_UNAVAILABLE", "Database is unavailable", 503)
    except SQLAlchemyError as exc:
        raise AppError("DATABASE_UNAVAILABLE", "Database is unavailable", 503) from exc
    return {"status": "ok", "database": "connected"}


@app.get("/dashboard", response_class=HTMLResponse, tags=["System"])
def dashboard():
    """Static dashboard; authentication and role checks are enforced on each API request."""
    return FileResponse(Path(__file__).parent / "templates" / "dashboard.html", media_type="text/html")
