from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.di.ket_noi import KetNoi
from app.infrastructure.http.phu_thuoc import get_current_user, get_db
from app.domain.models.nguoi_dung import UserRow
from app.application.schemas.danh_muc import CatalogResponse


router = APIRouter(prefix="/catalogs", tags=["Catalogs"])


@router.get("", response_model=CatalogResponse)
async def get_catalogs(_: UserRow = Depends(get_current_user), session: AsyncSession = Depends(get_db)) -> dict:
    """Reference data for filters and validation (banks, invoice providers, status/type values). Cached 1 hour."""
    return await KetNoi(session).xem_danh_muc().thuc_hien()
