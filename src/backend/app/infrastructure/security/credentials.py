from datetime import UTC, datetime, timedelta
import hashlib
import hmac
import secrets

import jwt
from pwdlib import PasswordHash

from app.core.config import settings


password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_hasher.verify(password, password_hash)


def create_access_token(*, user_id: int, username: str, role: str) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "user_id": user_id,
        "username": username,
        "role": role,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
    }
    return jwt.encode(
        payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> dict[str, object]:
    return jwt.decode(
        token,
        settings.jwt_secret_key.get_secret_value(),
        algorithms=[settings.jwt_algorithm],
    )


def read_access_token(token: str) -> tuple[int, int] | None:
    """(user_id, issued_at), hoặc None khi token sai, hết hạn hay thiếu trường."""
    try:
        payload = decode_access_token(token)
        return int(payload["sub"]), int(payload["iat"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        return None


def generate_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(otp: str) -> str:
    return "v2$" + hmac.new(
        settings.otp_hash_key.get_secret_value().encode(), otp.encode(), hashlib.sha256,
    ).hexdigest()


def legacy_otp_hash(otp: str) -> str:
    """Compatibility for unexpired pre-0005 rows only; never used to create codes."""
    return hmac.new(
        settings.jwt_secret_key.get_secret_value().encode(),
        otp.encode(),
        hashlib.sha256,
    ).hexdigest()


def verify_otp_hash(otp: str, expected_hash: str) -> bool:
    candidate = hash_otp(otp) if expected_hash.startswith("v2$") else legacy_otp_hash(otp)
    return hmac.compare_digest(candidate, expected_hash)
