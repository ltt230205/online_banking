"""Lỗi nghiệp vụ. Việc đổi sang HTTP response nằm ở infrastructure/http/error_handlers.py."""


class AppError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class QueryParameterError(ValueError):
    """A client-supplied sort/search value outside the whitelist; mapped to HTTP 422."""


class LoiTrungDuLieu(Exception):
    """Kho dữ liệu từ chối ghi vì vi phạm ràng buộc toàn vẹn (thường là UNIQUE)."""


def not_found(code: str, message: str) -> AppError:
    return AppError(code, message, 404)


def forbidden(message: str = "Permission denied") -> AppError:
    return AppError("PERMISSION_DENIED", message, 403)


def conflict(code: str, message: str) -> AppError:
    return AppError(code, message, 409)
