"""OTP/notification delivery through the MessageSender adapters."""

import logging

from sqlalchemy import select

from app.core.config import settings
from app.infrastructure.persistence.database import SessionLocal
from app.infrastructure.persistence.models import AuditLog, Notification, Transaction
from app.infrastructure.messaging import senders
from fakes import RecordingEmailSender
from test_transfers import create_transfer


def admin_headers(client):
    token = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@123"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_transfer_otp_and_success_are_emailed(client, customer_headers, outbox, caplog):
    caplog.set_level(logging.DEBUG)
    pending = create_transfer(client, customer_headers)
    assert pending.status_code == 201
    code = pending.json()["development_otp"]
    assert len(outbox) == 1
    otp_mail = outbox[0]
    assert otp_mail.destination == "customer1@bank.local"
    assert otp_mail.event_type == "OTP_TRANSFER"
    assert code in otp_mail.body and code not in otp_mail.summary

    done = client.post(f"/api/v1/transfers/{pending.json()['transaction_id']}/verify-otp",
                       headers=customer_headers, json={"otp": code})
    assert done.status_code == 200
    assert [m.event_type for m in outbox] == ["OTP_TRANSFER", "TRANSFER_SUCCESS"]
    assert "500.000 VND" in outbox[1].body
    assert all(code not in record.getMessage() for record in caplog.records)


def test_payment_otp_and_success_are_emailed(client, customer_headers, outbox):
    account = client.get("/api/v1/accounts", headers=customer_headers).json()[0]
    invoice = next(i for i in client.get("/api/v1/invoices", headers=customer_headers).json()["items"] if i["status"] == "UNPAID")
    pending = client.post("/api/v1/payments", headers=customer_headers,
                          json={"invoice_id": invoice["id"], "account_id": account["id"]})
    assert pending.status_code == 201
    assert outbox[-1].event_type == "OTP_BILL_PAYMENT"
    done = client.post(f"/api/v1/payments/{pending.json()['payment_id']}/verify-otp",
                       headers=customer_headers, json={"otp": pending.json()["development_otp"]})
    assert done.status_code == 200
    assert outbox[-1].event_type == "PAYMENT_SUCCESS"
    assert invoice["invoice_code"] in outbox[-1].body


def test_sms_channel_records_masked_mock_without_code(client, customer_headers, outbox, monkeypatch):
    monkeypatch.setattr(settings, "otp_channel", "sms")
    pending = create_transfer(client, customer_headers)
    assert pending.status_code == 201
    code = pending.json()["development_otp"]
    assert outbox == []
    with SessionLocal() as session:
        sms = session.scalars(select(Notification).where(Notification.event_type == "OTP_SMS_MOCK")).all()
    assert len(sms) == 1
    assert code not in sms[0].content
    assert "*" in sms[0].content


def test_both_channels(client, customer_headers, outbox, monkeypatch):
    monkeypatch.setattr(settings, "otp_channel", "both")
    assert create_transfer(client, customer_headers).status_code == 201
    assert len(outbox) == 1
    with SessionLocal() as session:
        assert session.scalars(select(Notification).where(Notification.event_type == "OTP_SMS_MOCK")).all()


def test_delivery_failure_keeps_transaction_and_is_audited(client, customer_headers, outbox, monkeypatch):
    monkeypatch.setattr(senders, "email_sender", lambda: RecordingEmailSender(outbox, fail=True))
    pending = create_transfer(client, customer_headers)
    assert pending.status_code == 201
    transaction_id = pending.json()["transaction_id"]
    done = client.post(f"/api/v1/transfers/{transaction_id}/verify-otp",
                       headers=customer_headers, json={"otp": pending.json()["development_otp"]})
    assert done.status_code == 200 and done.json()["status"] == "SUCCESS"
    with SessionLocal() as session:
        assert session.get(Transaction, transaction_id).status == "SUCCESS"
        failures = session.scalars(select(AuditLog).where(AuditLog.action == "NOTIFICATION_DELIVERY_FAILED")).all()
    assert [f.after_data["event_type"] for f in failures] == ["OTP_TRANSFER", "TRANSFER_SUCCESS"]
    assert all(f.after_data["error"] == "ConnectionRefusedError" for f in failures)


def test_kyc_decision_is_emailed(client, outbox):
    headers = admin_headers(client)
    registered = client.post("/api/v1/auth/register", json={
        "username": "kyc_mail_user", "password": "Password@123", "email": "kyc_mail_user@example.com",
        "phone": "0912345678", "full_name": "KYC Mail", "date_of_birth": "2000-01-01",
        "identity_number": "079200001234", "address": "Ha Noi",
    }).json()
    rejected = client.put(f"/api/v1/admin/customers/{registered['customer_id']}/kyc", headers=headers,
                          json={"status": "REJECTED", "rejection_reason": "Ảnh CCCD bị mờ"})
    assert rejected.status_code == 200
    assert outbox[-1].destination == "kyc_mail_user@example.com"
    assert outbox[-1].event_type == "KYC_REJECTED" and "Ảnh CCCD bị mờ" in outbox[-1].body


def test_development_otp_hidden_outside_development(client, customer_headers, monkeypatch, outbox):
    monkeypatch.setattr(settings, "app_env", "production")
    pending = create_transfer(client, customer_headers)
    assert pending.status_code == 201
    assert pending.json()["development_otp"] is None
    assert len(outbox) == 1  # the OTP still reaches the user by email
