from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class RoleRow:
    id: int
    name: str


@dataclass(frozen=True)
class UserCoreRow:
    id: int
    role_id: int
    username: str
    email: str
    password_hash: str
    status: str
    created_at: datetime
    last_login_at: datetime | None
    two_factor_enabled: bool
    password_changed_at: datetime | None


@dataclass(frozen=True)
class UserRow(UserCoreRow):
    """JOIN users + roles, used for authorization and user responses."""

    role_name: str
