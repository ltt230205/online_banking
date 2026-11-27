from dataclasses import replace
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.application.use_cases.auth.register import DangKy
from app.application.use_cases.auth.login import DangNhap
from app.application.use_cases.customers.review_kyc import DuyetKyc
from app.application.use_cases.users.create_staff import TaoNhanVien
from app.domain.errors import AppError, LoiTrungDuLieu
from app.infrastructure.security import credentials
from app.infrastructure.security.credentials import decode_access_token, hash_password
from app.application.schemas.auth import EmployeeCreateRequest, LoginRequest, RegisterRequest
from unit_builders import FakeNotificationService, customer, fake_session, role, user


pytestmark = pytest.mark.anyio


async def expect_error(coro, code: str, status: int) -> None:
    with pytest.raises(AppError) as error:
        await coro
    assert (error.value.code, error.value.status_code) == (code, status)


# ---- DuyetKyc -----------------------------------------------------------------

@pytest.fixture
def kyc():
    FakeNotificationService.instances = []
    audit = AsyncMock()
    pending = customer(kyc_status="PENDING", kyc_verified_at=None)
    customers = MagicMock(
        get=AsyncMock(return_value=pending), close_pending_kyc=AsyncMock(),
        update_kyc=AsyncMock(side_effect=lambda c, status, at: replace(c, kyc_status=status, kyc_verified_at=at, version=2)),
    )
    owner_repo = MagicMock(get=AsyncMock(return_value=user()))
    session = fake_session()
    svc = DuyetKyc(session, customers, owner_repo, MagicMock(ghi=audit), FakeNotificationService(session))
    svc.audit = audit
    return svc


async def test_review_unknown_customer(kyc):
    kyc.customers.get.return_value = None
    await expect_error(kyc.thuc_hien(1, "VERIFIED", None, actor_id=2), "CUSTOMER_NOT_FOUND", 404)


async def test_reject_requires_reason(kyc):
    await expect_error(kyc.thuc_hien(1, "REJECTED", None, actor_id=2), "REJECTION_REASON_REQUIRED", 422)
    kyc.customers.update_kyc.assert_not_awaited()


async def test_review_version_conflict(kyc):
    kyc.customers.update_kyc.side_effect = None
    kyc.customers.update_kyc.return_value = None
    await expect_error(kyc.thuc_hien(1, "VERIFIED", None, actor_id=2), "VERSION_CONFLICT", 409)
    kyc.phien.commit.assert_not_awaited()


async def test_approve_closes_request_audits_and_emails(kyc):
    updated = await kyc.thuc_hien(1, "VERIFIED", None, actor_id=2)
    assert updated.kyc_status == "VERIFIED" and updated.kyc_verified_at is not None
    kyc.customers.close_pending_kyc.assert_awaited_once_with(1, "APPROVED", 2, None)
    audit = kyc.audit.await_args.kwargs
    assert audit["action"] == "KYC_APPROVED" and audit["before"]["kyc_status"] == "PENDING"
    assert audit["after"] == {"kyc_status": "VERIFIED", "version": 2}
    kyc.phien.commit.assert_awaited_once()
    email = FakeNotificationService.all("emails")[0]
    assert email["event_type"] == "KYC_APPROVED" and email["email"] == "customer1@bank.local"


async def test_reject_keeps_reason(kyc):
    updated = await kyc.thuc_hien(1, "REJECTED", "Ảnh mờ", actor_id=2)
    assert updated.kyc_status == "REJECTED" and updated.kyc_verified_at is None
    kyc.customers.close_pending_kyc.assert_awaited_once_with(1, "REJECTED", 2, "Ảnh mờ")
    assert "Ảnh mờ" in FakeNotificationService.all("emails")[0]["body"]


# ---- đăng ký, đăng nhập, tạo nhân viên ----------------------------------------

@pytest.fixture
def auth():
    audit = AsyncMock()
    nhat_ky = MagicMock(ghi=audit)
    session = fake_session()
    users = MagicMock(
        find_duplicate=AsyncMock(return_value=None), get_role=AsyncMock(side_effect=role), set_last_login=AsyncMock(),
        create=AsyncMock(side_effect=lambda role_id, username, email, pw: user(id=50, username=username, email=email,
                                                                                password_hash=pw, role_id=role_id)),
        get_by_username=AsyncMock(return_value=user(password_hash=hash_password("Customer@123"))),
    )
    customers = MagicMock(identity_exists=AsyncMock(return_value=False), next_code=AsyncMock(return_value="CUS000099"),
                          create=AsyncMock(return_value=customer(id=99, user_id=50)))
    return SimpleNamespace(
        session=session, users=users, customers=customers, audit=audit,
        register=DangKy(session, users, customers, credentials, nhat_ky).thuc_hien,
        login=DangNhap(session, users, credentials, credentials, nhat_ky, MagicMock(), MagicMock(), MagicMock()).thuc_hien,
        create_employee=TaoNhanVien(session, users, credentials, nhat_ky).thuc_hien,
    )


def register_request() -> RegisterRequest:
    return RegisterRequest(username="new_user", password="Password@123", email="new@example.com", phone="0911222333",
                           full_name="New User", date_of_birth=date(2000, 1, 1), identity_number="079200009999")


async def test_register_rejects_duplicate_user(auth):
    auth.users.find_duplicate.return_value = user()
    await expect_error(auth.register(register_request()), "USER_ALREADY_EXISTS", 409)


async def test_register_rejects_duplicate_identity(auth):
    auth.customers.identity_exists.return_value = True
    await expect_error(auth.register(register_request()), "IDENTITY_ALREADY_EXISTS", 409)


async def test_register_hashes_password_and_commits(auth):
    created_user, created_customer = await auth.register(register_request())
    assert created_user.password_hash != "Password@123" and created_user.password_hash.startswith("$argon2")
    assert created_customer.id == 99
    assert auth.audit.await_args.kwargs["action"] == "CUSTOMER_CREATED"
    auth.session.commit.assert_awaited_once()


async def test_register_race_on_unique_constraint_rolls_back(auth):
    auth.customers.create.side_effect = LoiTrungDuLieu("duplicate")
    await expect_error(auth.register(register_request()), "DUPLICATE_DATA", 409)
    auth.session.rollback.assert_awaited_once()


async def test_login_wrong_password_is_audited(auth):
    await expect_error(auth.login(LoginRequest(username="customer1", password="Wrong@123")), "INVALID_CREDENTIALS", 401)
    assert auth.audit.await_args.kwargs["action"] == "LOGIN_FAILED"
    auth.users.set_last_login.assert_not_awaited()


async def test_login_inactive_user_rejected(auth):
    auth.users.get_by_username.return_value = user(status="LOCKED", password_hash=hash_password("Customer@123"))
    await expect_error(auth.login(LoginRequest(username="customer1", password="Customer@123")), "INVALID_CREDENTIALS", 401)


async def test_login_unknown_user_has_no_actor(auth):
    auth.users.get_by_username.return_value = None
    await expect_error(auth.login(LoginRequest(username="ghost", password="Customer@123")), "INVALID_CREDENTIALS", 401)
    assert auth.audit.await_args.kwargs["user_id"] is None


async def test_login_issues_jwt_with_role(auth):
    token = (await auth.login(LoginRequest(username="customer1", password="Customer@123"))).access_token
    claims = decode_access_token(token)
    assert claims["sub"] == "10" and claims["role"] == "CUSTOMER" and claims["exp"] > claims["iat"]
    assert auth.audit.await_args.kwargs["action"] == "LOGIN_SUCCESS"


async def test_create_employee_uses_employee_role(auth):
    created = await auth.create_employee(
        EmployeeCreateRequest(username="staff2", password="Employee@1234", email="staff2@example.com"), actor_id=1,
    )
    assert created.role_id == 2
    audit = auth.audit.await_args.kwargs
    assert (audit["user_id"], audit["action"], audit["resource_id"]) == (1, "EMPLOYEE_CREATED", 50)
