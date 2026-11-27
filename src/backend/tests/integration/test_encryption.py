"""Ciphertext at rest, uniqueness, migration over multiple batches, legacy OTP TTLs."""

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.infrastructure.security.encryption import blind_index, decrypt_field
from app.infrastructure.security.credentials import legacy_otp_hash
from app.infrastructure.persistence.database import engine
from scripts.seed_bulk import seed_bulk
from test_password_2fa import reset_token_from
from test_schema_migration import financial_snapshot
from test_transfers import create_transfer


def test_seed_and_registration_encrypt_and_preserve_uniqueness(client, customer_headers):
    with engine.connect() as db:
        row = db.execute(text("SELECT * FROM customers WHERE customer_code='CUS000001'")).mappings().one()
        assert row["identity_number"] != "ID000000001" and decrypt_field(row["identity_number"]) == "ID000000001"
        assert row["phone"] != "0900000001" and decrypt_field(row["phone"]) == "0900000001"
        assert row["phone_hash"] == blind_index("0900000001", "phone")
    profile = client.get("/api/v1/customers/me", headers=customer_headers).json()
    assert profile["identity_number"] == "*******0001" and "hash" not in str(profile.keys())
    data = dict(username="cipherprobe", email="cipher@example.com", password="Customer@123", phone="0912999999",
                full_name="Cipher Probe", date_of_birth="2000-01-01", identity_number="079299999999")
    assert client.post("/api/v1/auth/register", json=data).status_code == 201
    identity_duplicate = client.post("/api/v1/auth/register", json=data | {"username": "cipherprobe2", "email": "cipher2@example.com", "phone": "0912999998"})
    assert identity_duplicate.status_code == 409 and identity_duplicate.json()["error"]["code"] == "IDENTITY_ALREADY_EXISTS"
    phone_duplicate = client.post("/api/v1/auth/register", json=data | {"username": "cipherprobe3", "email": "cipher3@example.com", "identity_number": "079299999998"})
    assert phone_duplicate.status_code == 409


def test_encryption_migration_round_trip_with_bulk_data():
    seed_bulk(510, 1, rng_seed=11)
    before = financial_snapshot()
    with engine.connect() as db:
        rows = db.execute(text("SELECT id, identity_number, phone FROM customers ORDER BY id")).all()
        plain = [(r.id, decrypt_field(r.identity_number), decrypt_field(r.phone)) for r in rows]
    config = Config("alembic.ini")
    try:
        command.downgrade(config, "20261127_0004")
        with engine.connect() as db:
            assert list(db.execute(text("SELECT id, identity_number, phone FROM customers ORDER BY id"))) == plain
    finally:
        command.upgrade(config, "head")
    with engine.connect() as db:
        encrypted = db.execute(text("SELECT id, identity_number, phone, identity_number_hash, phone_hash FROM customers ORDER BY id")).all()
    assert [(r.id, decrypt_field(r.identity_number), decrypt_field(r.phone)) for r in encrypted] == plain
    assert all(r.identity_number_hash == blind_index(identity, "identity_number") and r.phone_hash == blind_index(phone, "phone")
               for r, (_, identity, phone) in zip(encrypted, plain))
    assert financial_snapshot() == before


def test_legacy_transfer_otp_works_once_and_expiry_still_applies(client, customer_headers):
    pending = create_transfer(client, customer_headers).json()
    with engine.begin() as db:
        db.execute(text("UPDATE otp_codes SET code_hash=:hash WHERE transaction_id=:id"),
                   {"hash": legacy_otp_hash(pending["development_otp"]), "id": pending["transaction_id"]})
    url = f"/api/v1/transfers/{pending['transaction_id']}/verify-otp"
    assert client.post(url, headers=customer_headers, json={"otp": pending["development_otp"]}).status_code == 200
    assert client.post(url, headers=customer_headers, json={"otp": pending["development_otp"]}).status_code == 409
    pending = create_transfer(client, customer_headers).json()
    with engine.begin() as db:
        db.execute(text("UPDATE otp_codes SET code_hash=:hash, created_at=now()-interval '6 minutes', "
                        "expires_at=now()-interval '1 second' WHERE transaction_id=:id"),
                   {"hash": legacy_otp_hash(pending["development_otp"]), "id": pending["transaction_id"]})
    expired = client.post(f"/api/v1/transfers/{pending['transaction_id']}/verify-otp", headers=customer_headers,
                          json={"otp": pending["development_otp"]})
    assert expired.json()["error"]["code"] == "OTP_EXPIRED"


def test_legacy_reset_token_is_consumed_once(client, outbox):
    client.post("/api/v1/auth/forgot-password", json={"email": "customer1@bank.local"})
    token = reset_token_from(outbox)
    with engine.begin() as db:
        db.execute(text("UPDATE otp_codes SET code_hash=:hash WHERE purpose='PASSWORD_RESET'"), {"hash": legacy_otp_hash(token)})
    data = {"token": token, "new_password": "Changed@123"}
    assert client.post("/api/v1/auth/reset-password", json=data).status_code == 200
    assert client.post("/api/v1/auth/reset-password", json=data).status_code == 400


def test_legacy_login_otp_preserves_challenge_rules(client, customer_headers):
    client.put("/api/v1/auth/2fa", headers=customer_headers, json={"enabled": True, "password": "Customer@123"})
    challenge = client.post("/api/v1/auth/login", json={"username": "customer1", "password": "Customer@123"}).json()
    with engine.begin() as db:
        db.execute(text("UPDATE otp_codes SET code_hash=:hash WHERE id=:id"),
                   {"hash": legacy_otp_hash(challenge["development_otp"]), "id": challenge["challenge_id"]})
    data = {"challenge_id": challenge["challenge_id"], "otp": challenge["development_otp"]}
    assert client.post("/api/v1/auth/login/2fa", json=data).json()["access_token"]
    assert client.post("/api/v1/auth/login/2fa", json=data).status_code == 400
