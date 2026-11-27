from collections.abc import AsyncGenerator, Callable

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.di.ket_noi import KetNoi
from app.domain.loi import forbidden
from app.domain.models.nguoi_dung import UserRow
from app.infrastructure.db.session import AsyncSessionLocal
from app.infrastructure.logging import set_current_user_id


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


async def get_current_user(token: str = Depends(oauth2_scheme), session: AsyncSession = Depends(get_db)) -> UserRow:
    user = await KetNoi(session).xac_thuc_token().thuc_hien(token)
    set_current_user_id(user.id)
    return user


def require_roles(*roles: str) -> Callable[..., UserRow]:
    async def dependency(user: UserRow = Depends(get_current_user)) -> UserRow:
        if user.role_name not in roles:
            raise forbidden()
        return user

    return dependency
