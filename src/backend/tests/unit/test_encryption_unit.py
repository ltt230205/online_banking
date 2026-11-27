from cryptography.fernet import Fernet, InvalidToken
from pydantic import SecretStr
import pytest

from app.core.config import settings
from app.infrastructure.security.encryption import blind_index, decrypt_field, encrypt_field
from app.infrastructure.security.credentials import hash_otp, legacy_otp_hash, verify_otp_hash


def test_ciphertext_is_random_and_tampering_fails():
    first, second = encrypt_field("079200001234"), encrypt_field("079200001234")
    assert first != second and decrypt_field(first) == decrypt_field(second) == "079200001234"
    with pytest.raises(InvalidToken):
        decrypt_field(first[:-5] + "aaaaa")


def test_wrong_encryption_key_fails_closed(monkeypatch):
    encrypted = encrypt_field("0901234567")
    monkeypatch.setattr(settings, "data_encryption_key", SecretStr(Fernet.generate_key().decode()))
    with pytest.raises(InvalidToken):
        decrypt_field(encrypted)


def test_blind_indexes_are_deterministic_and_scoped():
    assert blind_index("0901234567", "phone") == blind_index("0901234567", "phone")
    assert blind_index("0901234567", "phone") != blind_index("0901234567", "identity_number")
    with pytest.raises(ValueError):
        blind_index("probe", "full_name")


def test_new_otp_does_not_depend_on_jwt_key(monkeypatch):
    hashed = hash_otp("123456")
    assert hashed.startswith("v2$") and len(hashed) == 67
    monkeypatch.setattr(settings, "jwt_secret_key", SecretStr("another-jwt-key"))
    assert verify_otp_hash("123456", hashed) and not verify_otp_hash("654321", hashed)


def test_legacy_otp_compatibility():
    assert verify_otp_hash("123456", legacy_otp_hash("123456"))
    assert not verify_otp_hash("654321", legacy_otp_hash("123456"))
