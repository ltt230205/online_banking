from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.di.wiring import KetNoi
from app.domain.errors import AppError
from app.infrastructure.http.dependencies import get_db


DASHBOARD_PAGE = Path(__file__).resolve().parents[3] / "templates" / "dashboard.html"
router = APIRouter(tags=["System"])


@router.get("/")
def root() -> dict[str, str]:
    return {"message": settings.app_name, "docs": "/docs", "openapi": "/openapi.json"}


@router.get("/health")
async def health(session: AsyncSession = Depends(get_db)) -> dict[str, str]:
    try:
        if not await KetNoi(session).kiem_tra_suc_khoe().thuc_hien():
            raise AppError("DATABASE_UNAVAILABLE", "Database is unavailable", 503)
    except SQLAlchemyError as exc:
        raise AppError("DATABASE_UNAVAILABLE", "Database is unavailable", 503) from exc
    return {"status": "ok", "database": "connected"}


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    """Static dashboard; authentication and role checks are enforced on each API request."""
    return FileResponse(DASHBOARD_PAGE, media_type="text/html")
