from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.repositories.rows import UserRow
from app.schemas.catalog import CatalogResponse
from app.services.catalog_service import CatalogService


router = APIRouter(prefix="/catalogs", tags=["Catalogs"])


@router.get("", response_model=CatalogResponse)
async def get_catalogs(_: UserRow = Depends(get_current_user), session: AsyncSession = Depends(get_db)) -> dict:
    """Reference data for filters and validation (banks, invoice providers, status/type values). Cached 1 hour."""
    return await CatalogService(session).get()
