"""Forgot/reset/change password, token revocation and optional login 2FA."""

import re
import time

from sqlalchemy import select

from app.infrastructure.persistence.database import SessionLocal
from app.infrastructure.persistence.models import AuditLog, OtpCode, User


def login(client, username="customer1", password="Customer@123"):
    return client.post("/api/v1/auth/login", json={"username": username, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def reset_token_from(outbox):
    mail = next(m for m in reversed(outbox) if m.event_type == "PASSWORD_RESET_REQUESTED")
    return re.search(r"\n\n(\S{40,})\n\n", mail.body).group(1)


def test_forgot_password_does_not_reveal_accounts(client, outbox):
    known = client.post("/api/v1/auth/forgot-password", json={"email": "CUSTOMER1@bank.local"})
    unknown = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()
    assert [m.event_type for m in outbox] == ["PASSWORD_RESET_REQUESTED"]
    token = reset_token_from(outbox)
    with SessionLocal() as session:
        stored = session.scalars(select(OtpCode).where(OtpCode.purpose == "PASSWORD_RESET")).all()
    assert len(stored) == 1 and token not in stored[0].code_hash
    assert 14 * 60 < (stored[0].expires_at - stored[0].created_at).total_seconds() <= 15 * 60 + 1


def test_reset_password_flow_is_single_use_and_revokes_tokens(client, outbox):
    old_token = login(client).json()["access_token"]
    client.post("/api/v1/auth/forgot-password", json={"email": "customer1@bank.local"})
    first = reset_token_from(outbox)
    client.post("/api/v1/auth/forgot-password", json={"email": "customer1@bank.local"})
    token = reset_token_from(outbox)
    assert token != first
    stale = client.post("/api/v1/auth/reset-password", json={"token": first, "new_password": "Changed@123"})
    assert stale.status_code == 400 and stale.json()["error"]["code"] == "INVALID_RESET_TOKEN"

    weak = client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": "weakpass"})
    assert weak.status_code == 422
    time.sleep(1.1)  # iat has second precision; make the old token strictly older than the change
    done = client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": "Changed@123"})
    assert done.status_code == 200
    again = client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": "Changed@456"})
    assert again.json()["error"]["code"] == "INVALID_RESET_TOKEN"

    revoked = client.get("/api/v1/auth/me", headers=bearer(old_token))
    assert revoked.status_code == 401 and revoked.json()["error"]["code"] == "TOKEN_REVOKED"
    assert login(client).status_code == 401
    assert login(client, password="Changed@123").status_code == 200
    assert outbox[-1].event_type == "PASSWORD_RESET"
    with SessionLocal() as session:
        actions = set(session.scalars(select(AuditLog.action).where(AuditLog.action.like("PASSWORD_%"))))
    assert {"PASSWORD_RESET_REQUESTED", "PASSWORD_RESET"} <= actions


def test_change_password_returns_fresh_token(client, outbox):
    old = login(client).json()["access_token"]
    wrong = client.post("/api/v1/auth/change-password", headers=bearer(old),
                        json={"current_password": "Nope@1234", "new_password": "Changed@123"})
    assert wrong.status_code == 401
    same = client.post("/api/v1/auth/change-password", headers=bearer(old),
                       json={"current_password": "Customer@123", "new_password": "Customer@123"})
    assert same.status_code == 422
    time.sleep(1.1)
    changed = client.post("/api/v1/auth/change-password", headers=bearer(old),
                          json={"current_password": "Customer@123", "new_password": "Changed@123"})
    assert changed.status_code == 200
    fresh = changed.json()["access_token"]
    assert client.get("/api/v1/auth/me", headers=bearer(fresh)).status_code == 200
    assert client.get("/api/v1/auth/me", headers=bearer(old)).json()["error"]["code"] == "TOKEN_REVOKED"
    assert outbox[-1].event_type == "PASSWORD_CHANGED"


def test_two_factor_login(client, outbox):
    token = login(client).json()["access_token"]
    assert client.put("/api/v1/auth/2fa", headers=bearer(token), json={"enabled": True, "password": "bad"}).status_code == 401
    enabled = client.put("/api/v1/auth/2fa", headers=bearer(token), json={"enabled": True, "password": "Customer@123"})
    assert enabled.json() == {"two_factor_enabled": True}
    with SessionLocal() as session:
        assert session.scalar(select(User.two_factor_enabled).where(User.username == "customer1")) is True

    challenge = login(client).json()
    assert challenge["access_token"] is None and challenge["two_factor_required"] is True
    code = challenge["development_otp"]
    assert outbox[-1].event_type == "OTP_LOGIN_2FA" and code in outbox[-1].body
    form = client.post("/api/v1/auth/token", data={"username": "customer1", "password": "Customer@123"})
    assert form.status_code == 401 and form.json()["error"]["code"] == "TWO_FACTOR_REQUIRED"

    challenge = login(client).json()  # a new challenge replaces the previous one
    wrong = "000000" if challenge["development_otp"] != "000000" else "111111"
    bad = client.post("/api/v1/auth/login/2fa", json={"challenge_id": challenge["challenge_id"], "otp": wrong})
    assert bad.status_code == 400
    ok = client.post("/api/v1/auth/login/2fa", json={"challenge_id": challenge["challenge_id"], "otp": challenge["development_otp"]})
    assert ok.status_code == 200 and ok.json()["access_token"]
    reuse = client.post("/api/v1/auth/login/2fa", json={"challenge_id": challenge["challenge_id"], "otp": challenge["development_otp"]})
    assert reuse.status_code == 400
    transfer_otp = client.post("/api/v1/auth/login/2fa", json={"challenge_id": 999999, "otp": "123456"})
    assert transfer_otp.status_code == 400

    client.put("/api/v1/auth/2fa", headers=bearer(ok.json()["access_token"]), json={"enabled": False, "password": "Customer@123"})
    assert login(client).json()["access_token"]
    with SessionLocal() as session:
        assert session.scalar(select(User.two_factor_enabled).where(User.username == "customer1")) is False


def test_staff_two_factor_uses_email_without_phone(client, outbox, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "otp_channel", "sms")
    token = login(client, "admin", "Admin@123").json()["access_token"]
    client.put("/api/v1/auth/2fa", headers=bearer(token), json={"enabled": True, "password": "Admin@123"})
    challenge = login(client, "admin", "Admin@123").json()
    assert challenge["two_factor_required"] and outbox[-1].destination == "admin@bank.local"
