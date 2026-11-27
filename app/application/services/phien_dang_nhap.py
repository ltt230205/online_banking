from dataclasses import dataclass

from app.domain.models.nguoi_dung import UserRow
from app.domain.ports.bao_mat import MaThongBao


@dataclass(frozen=True)
class LoginResult:
    access_token: str | None = None
    challenge_id: int | None = None
    code: str | None = None  # plain 2FA code, only for development_otp


def cap_token(token: MaThongBao, user: UserRow) -> str:
    return token.create_access_token(user_id=user.id, username=user.username, role=user.role_name)
