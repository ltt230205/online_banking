"""Lắp ráp cho job xuất file chạy trong worker (ngoài request HTTP)."""

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.di.wiring import KetNoi


async def build_export(kind: str, fmt: str, filters: dict, user_id: int) -> dict:
    # Each job runs in its own event loop: a private, unpooled engine never shares connections across loops.
    engine = create_async_engine(settings.database_url, poolclass=NullPool, hide_parameters=True)
    try:
        async with async_sessionmaker(bind=engine, expire_on_commit=False)() as session:
            return await KetNoi(session).chay_xuat_file().thuc_hien(kind, fmt, filters, user_id)
    finally:
        await engine.dispose()
