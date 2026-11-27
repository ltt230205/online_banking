from app.domain.loi import AppError
from app.domain.models.nguoi_dung import UserRow
from app.domain.ports.bao_mat import MaThongBao
from app.domain.ports.kho_du_lieu import KhoNguoiDung


class XacThucToken:
    def __init__(self, users: KhoNguoiDung, token: MaThongBao) -> None:
        self.users = users
        self.token = token

    async def thuc_hien(self, access_token: str) -> UserRow:
        claims = self.token.read_access_token(access_token)
        if claims is None:
            raise AppError("INVALID_TOKEN", "Authentication token is invalid or expired", 401)
        user_id, issued_at = claims
        user = await self.users.get(user_id)
        if user is None or user.status != "ACTIVE":
            raise AppError("INVALID_TOKEN", "User is unavailable", 401)
        # Tokens issued before the last password reset/change are revoked (iat has 1-second precision).
        if user.password_changed_at is not None and issued_at < int(user.password_changed_at.timestamp()):
            raise AppError("TOKEN_REVOKED", "Token was issued before the password changed; sign in again", 401)
        return user
