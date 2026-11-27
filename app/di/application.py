"""Tạo ứng dụng FastAPI."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from slowapi.errors import RateLimitExceeded

from app.config import settings
from app.infrastructure.http.middleware import RequestContextMiddleware, SecurityHeadersMiddleware
from app.infrastructure.http.rate_limit import limiter, rate_limit_exceeded_handler
from app.infrastructure.http.routes import (
    reports, transfers, jobs, catalogs, transactions, system, invoices, customers, payees, admin,
    accounts, payments, notifications, auth,
)
from app.infrastructure.http.error_handlers import register_exception_handlers
from app.infrastructure.logging import configure_logging


APP_DIR = Path(__file__).resolve().parents[1]
API_PREFIX = "/api/v1"
OPENAPI_TAGS = [
    "Authentication", "Customers", "Accounts", "Transfers", "Transactions", "Payees", "Invoices", "Payments",
    "Reports", "Admin", "Catalogs", "Notifications", "Jobs", "System",
]


def tao_ung_dung() -> FastAPI:
    configure_logging(settings.log_level)
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Service-oriented backend for the Banking Management System.",
        openapi_tags=[{"name": name} for name in OPENAPI_TAGS],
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

    app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")

    for module in (
        auth, customers, accounts, transfers, transactions, payees, invoices, payments, reports,
        admin, catalogs, notifications, jobs,
    ):
        app.include_router(module.router, prefix=API_PREFIX)
    app.include_router(system.router)
    return app
