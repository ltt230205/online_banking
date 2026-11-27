from typing import Any


SENSITIVE_KEYS = {"password", "password_hash", "token", "access_token", "refresh_token", "otp", "code_hash"}


def redact(data: dict[str, Any] | None) -> dict[str, Any] | None:
    if data is None:
        return None
    return {key: "[REDACTED]" if key.lower() in SENSITIVE_KEYS else value for key, value in data.items()}
