from typing import Protocol


class PhienGiaoDich(Protocol):
    """Ranh giới transaction mà use case điều khiển."""

    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...


class CauHinh(Protocol):
    """Các giá trị cấu hình mà nghiệp vụ cần."""

    app_env: str
    otp_channel: str
    password_reset_ttl_minutes: int
    job_result_ttl_seconds: int
