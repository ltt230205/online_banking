from typing import Protocol


class BamMatKhau(Protocol):
    def hash_password(self, password: str) -> str: ...

    def verify_password(self, password: str, password_hash: str) -> bool: ...


class MaThongBao(Protocol):
    """JWT truy cập."""

    def create_access_token(self, *, user_id: int, username: str, role: str) -> str: ...

    def read_access_token(self, token: str) -> tuple[int, int] | None:
        """(user_id, issued_at) hoặc None khi token sai/hết hạn."""


class MaOtp(Protocol):
    def generate_otp(self) -> str: ...

    def hash_otp(self, otp: str) -> str: ...

    def legacy_otp_hash(self, otp: str) -> str: ...

    def verify_otp_hash(self, otp: str, expected_hash: str) -> bool: ...
