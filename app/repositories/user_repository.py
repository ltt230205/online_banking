from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.db import execute, query, query_one, scalar
from app.repositories.rows import RoleRow, UserRow


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session


    async def get(self, user_id: int) -> UserRow | None:
        return await query_one(self.session, "SELECT * FROM fn_user_get(:id)", {"id": user_id}, UserRow)

    async def get_by_username(self, username: str) -> UserRow | None:
        return await query_one(self.session, "SELECT * FROM fn_user_get_by_username(:username)", {"username": username}, UserRow)

    async def find_duplicate(self, username: str, email: str) -> UserRow | None:
        return await query_one(self.session, "SELECT * FROM fn_user_find_duplicate(:username, :email)", {"username": username, "email": email}, UserRow)

    async def get_role(self, name: str) -> RoleRow:
        role = await query_one(self.session, "SELECT * FROM fn_role_get_by_name(:name)", {"name": name}, RoleRow)
        if role is None:
            raise LookupError(f"Missing role {name}")
        return role

    async def create(self, role_id: int, username: str, email: str, password_hash: str) -> UserRow:
        user_id = await scalar(
            self.session, "SELECT fn_user_create(:role_id, :username, :email, :password_hash)",
            {"role_id": role_id, "username": username, "email": email, "password_hash": password_hash},
        )
        return await self.get(user_id)

    async def set_last_login(self, user_id: int, at: datetime) -> None:
        await execute(self.session, "CALL sp_user_set_last_login(:id, :at)", {"id": user_id, "at": at})

    async def list_users(self, offset: int, limit: int) -> list[UserRow]:
        return await query(self.session, "SELECT * FROM fn_user_list(:offset, :limit)", {"offset": offset, "limit": limit}, UserRow)
