"""Structured JSON logging with per-request context and secret redaction.

Policy: code must not pass passwords, tokens, OTP codes, identity numbers or full
phone numbers to the logger. The redaction below is a second line of defence for
values that slip through (exception text, third-party messages, ``extra`` keys).
"""

from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime
import json
import logging
import re
import sys
from typing import Any


@dataclass
class RequestContext:
    request_id: str
    user_id: int | None = None


_request_context: ContextVar[RequestContext | None] = ContextVar("request_context", default=None)


def bind_request_context(request_id: str):
    return _request_context.set(RequestContext(request_id))


def reset_request_context(token) -> None:
    _request_context.reset(token)


def current_request_context() -> RequestContext | None:
    return _request_context.get()


def set_current_user_id(user_id: int) -> None:
    # The context object is shared by reference, so this is visible to the
    # middleware even if the dependency ran in a copied context.
    context = _request_context.get()
    if context is not None:
        context.user_id = user_id


SENSITIVE_KEYS = frozenset({
    "password", "new_password", "current_password", "password_hash", "token", "access_token", "refresh_token",
    "authorization", "otp", "otp_code", "code", "code_hash", "development_otp", "identity_number", "phone",
    "secret", "smtp_password", "data_encryption_key", "data_hash_key", "otp_hash_key",
    "identity_number_hash", "phone_hash",
})
REDACTED = "[REDACTED]"
_PATTERNS = (
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]+"), "Bearer " + REDACTED),
    (re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+"), REDACTED),
    (re.compile(r"(?i)((?:password|otp|token|secret)[\"']?\s*[:=]\s*[\"']?)[^\s,\"'}]+"), r"\1" + REDACTED),
    # 9+ digit runs cover identity numbers, phone numbers and account numbers.
    (re.compile(r"(?<!\d)(\d{5,})(\d{4})(?!\d)"), lambda m: "*" * len(m.group(1)) + m.group(2)),
)


def redact_text(value: str) -> str:
    for pattern, replacement in _PATTERNS:
        value = pattern.sub(replacement, value)
    return value


def redact_value(key: str, value: Any) -> Any:
    if key.lower() in SENSITIVE_KEYS:
        return REDACTED
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        return {k: redact_value(str(k), v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_value(key, item) for item in value]
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return redact_text(str(value))


_STANDARD_ATTRS = frozenset(vars(logging.LogRecord("", 0, "", 0, "", None, None))) | {"message", "asctime", "taskName"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_text(record.getMessage()),
        }
        payload["request_id"] = getattr(record, "request_id", None)
        payload["user_id"] = getattr(record, "user_id", None)
        for key, value in record.__dict__.items():
            if key not in _STANDARD_ATTRS and key not in payload:
                payload[key] = redact_value(key, value)
        if record.exc_info:
            payload["exception"] = redact_text(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False, default=str)


_configured = False


def _install_record_factory() -> None:
    """Stamp request_id/user_id when a record is created, while the request context is still bound."""
    previous = logging.getLogRecordFactory()

    def factory(*args: Any, **kwargs: Any) -> logging.LogRecord:
        record = previous(*args, **kwargs)
        context = _request_context.get()
        record.request_id = context.request_id if context else None
        record.user_id = context.user_id if context else None
        return record

    logging.setLogRecordFactory(factory)


def configure_logging(level: str = "INFO") -> None:
    """Route the root, application and uvicorn loggers through one JSON handler."""
    global _configured
    root = logging.getLogger()
    root.setLevel(level.upper())
    if not _configured:
        _install_record_factory()
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        handler.set_name("json")
        root.addHandler(handler)
        _configured = True
    for name in ("uvicorn", "uvicorn.error"):
        uvicorn_logger = logging.getLogger(name)
        uvicorn_logger.handlers.clear()
        uvicorn_logger.propagate = True
    # The request middleware writes one access line with request_id/user_id/duration.
    access = logging.getLogger("uvicorn.access")
    access.handlers.clear()
    access.propagate = False
    access.disabled = True
