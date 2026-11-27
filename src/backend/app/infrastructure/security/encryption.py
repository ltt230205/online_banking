"""Authenticated encryption for customer fields; deterministic, field-scoped blind indexes."""

import hashlib
import hmac

from cryptography.fernet import Fernet

from app.core.config import settings


def encrypt_field(value: str) -> str:
    return Fernet(settings.data_encryption_key.get_secret_value().encode()).encrypt(value.encode()).decode()


def decrypt_field(value: str) -> str:
    # Fail closed on a wrong key or tampering; never silently return ciphertext/plaintext.
    return Fernet(settings.data_encryption_key.get_secret_value().encode()).decrypt(value.encode()).decode()


def blind_index(value: str, field: str) -> str:
    if field not in {"identity_number", "phone"}:
        raise ValueError("Unsupported encrypted field")
    return hmac.new(settings.data_hash_key.get_secret_value().encode(),
                    (field + ":" + value).encode(), hashlib.sha256).hexdigest()
