from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.sql import execute, order_clause, query, query_one, scalar, search_clause
from app.domain.models.user import RoleRow, UserRow


USER_SQL = "SELECT u.*, r.name AS role_name FROM users u JOIN roles r ON r.id = u.role_id"


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, user_id: int) -> UserRow | None:
        return await query_one(self.session, USER_SQL + " WHERE u.id=:id AND u.is_deleted=false", {"id": user_id}, UserRow)

    async def get_by_username(self, username: str) -> UserRow | None:
        return await query_one(self.session, USER_SQL + " WHERE u.username=:username AND u.is_deleted=false", {"username": username}, UserRow)

    async def find_duplicate(self, username: str, email: str) -> UserRow | None:
        return await query_one(self.session, USER_SQL + " WHERE u.username=:username OR u.email=:email", {"username": username, "email": email}, UserRow)

    async def get_role(self, name: str) -> RoleRow:
        role = await query_one(self.session, "SELECT id, name FROM roles WHERE name=:name", {"name": name}, RoleRow)
        if role is None:
            raise LookupError(f"Missing role {name}")
        return role

    async def create(self, role_id: int, username: str, email: str, password_hash: str) -> UserRow:
        user_id = await scalar(
            self.session,
            "INSERT INTO users(role_id, username, email, password_hash, status) "
            "VALUES (:role_id, :username, :email, :password_hash, 'ACTIVE') RETURNING id",
            {"role_id": role_id, "username": username, "email": email, "password_hash": password_hash},
        )
        return await self.get(user_id)

    async def set_last_login(self, user_id: int, at: datetime) -> None:
        await execute(self.session, "UPDATE users SET last_login_at=:at WHERE id=:id", {"id": user_id, "at": at})

    SORT_COLUMNS = {"id": "u.id", "username": "u.username", "email": "u.email", "status": "u.status",
                    "role": "r.name", "created_at": "u.created_at", "last_login_at": "u.last_login_at"}
    SEARCH_COLUMNS = ("u.username", "u.email")

    async def list_users(self, offset: int, limit: int, q: str | None = None, sort: str | None = None) -> tuple[list[UserRow], int]:
        search, params = search_clause(q, self.SEARCH_COLUMNS)
        filters = " WHERE u.is_deleted=false" + (" AND " + search if search else "")
        total = int(await scalar(self.session, "SELECT COUNT(*) FROM users u JOIN roles r ON r.id=u.role_id" + filters, params) or 0)
        order = order_clause(sort, self.SORT_COLUMNS, "id", "u.id")
        rows = await query(self.session, USER_SQL + filters + order + " OFFSET :offset LIMIT :limit",
                           {**params, "offset": offset, "limit": limit}, UserRow)
        return rows, total

    async def get_by_email(self, email: str) -> UserRow | None:
        return await query_one(self.session, USER_SQL + " WHERE lower(u.email)=lower(:email) AND u.is_deleted=false",
                               {"email": email}, UserRow)

    async def set_password(self, user_id: int, password_hash: str, changed_at: datetime) -> None:
        await execute(self.session, "UPDATE users SET password_hash=:hash, password_changed_at=:at WHERE id=:id",
                      {"id": user_id, "hash": password_hash, "at": changed_at})

    async def set_two_factor(self, user_id: int, enabled: bool) -> None:
        await execute(self.session, "UPDATE users SET two_factor_enabled=:enabled WHERE id=:id",
                      {"id": user_id, "enabled": enabled})
