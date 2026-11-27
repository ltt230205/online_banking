from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.application.schemas.giao_dich import TransferRequest
from app.application.services.khach_hang_hien_tai import HoSoKhachHang
from app.application.services.otp import otp_cho_moi_truong_phat_trien
from app.application.use_cases.transfers.tao_chuyen_tien import TaoChuyenTien
from app.application.use_cases.transfers.xac_nhan_chuyen_tien import XacNhanChuyenTien
from app.domain.loi import AppError
from app.infrastructure.gateway.lien_ngan_hang import InterbankGateway
from unit_builders import FakeNotificationService, account, customer, fake_session, transaction, user, with_balance


pytestmark = pytest.mark.anyio


@pytest.fixture
def service():
    FakeNotificationService.instances = []
    session = fake_session()
    audit = AsyncMock()
    customers = MagicMock(get_by_user_id=AsyncMock(return_value=customer()))
    accounts = MagicMock(
        get=AsyncMock(return_value=account()),
        get_by_number=AsyncMock(return_value=account(id=2, customer_id=2, account_number="1000000002", customer_name="Tran Thi B")),
        lock_accounts=AsyncMock(), set_balance=AsyncMock(return_value=True), add_entry=AsyncMock(),
    )
    transactions = MagicMock(
        create=AsyncMock(return_value=transaction()), get=AsyncMock(return_value=transaction()),
        set_status=AsyncMock(side_effect=lambda tid, status, **kw: transaction(status=status)),
    )
    otp = MagicMock(create=AsyncMock(return_value="123456"), verify=AsyncMock())
    common = (session, HoSoKhachHang(customers), accounts, transactions, otp, MagicMock(ghi=audit),
              FakeNotificationService(session))
    return SimpleNamespace(
        session=session, customers=customers, accounts=accounts, transactions=transactions, otp=otp, audit=audit,
        create=TaoChuyenTien(*common).thuc_hien,
        verify_and_execute=XacNhanChuyenTien(
            *common, InterbankGateway(), MagicMock(delete=AsyncMock(), key=lambda *p: ":".join(map(str, p)))).thuc_hien,
    )


def request(**overrides) -> TransferRequest:
    values = dict(source_account_id=1, destination_account_number="1000000002", bank_code="OUR_BANK",
                  amount=Decimal("200000"), description="test")
    return TransferRequest(**{**values, **overrides})


async def expect_error(coro, code: str, status: int) -> None:
    with pytest.raises(AppError) as error:
        await coro
    assert (error.value.code, error.value.status_code) == (code, status)


# ---- create -----------------------------------------------------------------

async def test_create_requires_customer_profile(service):
    service.customers.get_by_user_id.return_value = None
    await expect_error(service.create(user(), request()), "CUSTOMER_NOT_FOUND", 404)


async def test_create_requires_verified_kyc(service):
    service.customers.get_by_user_id.return_value = customer(kyc_status="PENDING")
    await expect_error(service.create(user(), request()), "KYC_NOT_VERIFIED", 403)


async def test_create_rejects_foreign_source_account(service):
    service.accounts.get.return_value = account(customer_id=99)
    await expect_error(service.create(user(), request()), "ACCOUNT_NOT_FOUND", 404)


async def test_create_rejects_locked_source(service):
    service.accounts.get.return_value = account(status="LOCKED")
    await expect_error(service.create(user(), request()), "ACCOUNT_LOCKED", 409)


async def test_create_rejects_insufficient_balance(service):
    service.accounts.get.return_value = with_balance(account(), "100")
    await expect_error(service.create(user(), request()), "INSUFFICIENT_BALANCE", 409)


async def test_create_rejects_unknown_internal_destination(service):
    service.accounts.get_by_number.return_value = None
    await expect_error(service.create(user(), request()), "ACCOUNT_NOT_FOUND", 404)


async def test_create_rejects_same_account(service):
    service.accounts.get_by_number.return_value = account()
    await expect_error(service.create(user(), request()), "SAME_ACCOUNT_TRANSFER", 422)


async def test_create_rejects_currency_mismatch(service):
    service.accounts.get_by_number.return_value = account(id=2, customer_id=2, currency="USD")
    await expect_error(service.create(user(), request()), "DESTINATION_ACCOUNT_INVALID", 409)


async def test_create_pending_transfer_sends_otp_after_commit(service):
    order: list[str] = []
    service.session.commit.side_effect = lambda: order.append("commit")
    original = FakeNotificationService.send_otp

    async def tracking_send(self, **kwargs):
        order.append("send_otp")
        await original(self, **kwargs)

    FakeNotificationService.send_otp = tracking_send
    try:
        created, code = await service.create(user(), request(bank_code="local"))
    finally:
        FakeNotificationService.send_otp = original
    assert (created.status, code) == ("PENDING", "123456")
    kwargs = service.transactions.create.await_args.kwargs
    assert kwargs["kind"] == "INTERNAL_TRANSFER" and kwargs["bank_code"] == "LOCAL" and kwargs["destination_id"] == 2
    service.otp.create.assert_awaited_once_with(user_id=10, purpose="TRANSFER", transaction_id=100)
    assert order == ["commit", "send_otp"]
    sent = FakeNotificationService.all("otps")[0]
    assert sent["email"] == "customer1@bank.local" and sent["phone"] == "0901234567" and sent["code"] == "123456"


async def test_create_interbank_has_no_destination_account(service):
    service.transactions.create.return_value = transaction(transaction_type="INTERBANK_TRANSFER", destination_account_id=None)
    await service.create(user(), request(bank_code="VCB", destination_account_number="999"))
    service.accounts.get_by_number.assert_not_awaited()
    kwargs = service.transactions.create.await_args.kwargs
    assert kwargs["kind"] == "INTERBANK_TRANSFER" and kwargs["destination_id"] is None


# ---- verify_and_execute -----------------------------------------------------

def lock(service, source_balance="1000000", destination_balance="500000"):
    service.accounts.lock_accounts.return_value = {
        1: with_balance(account(), source_balance),
        2: with_balance(account(id=2, customer_id=2, account_number="1000000002"), destination_balance),
    }


async def test_verify_rejects_missing_transaction(service):
    service.transactions.get.return_value = None
    await expect_error(service.verify_and_execute(user(), 100, "123456"), "TRANSACTION_NOT_FOUND", 404)


async def test_verify_rejects_other_customers_transaction(service):
    service.accounts.get.return_value = account(customer_id=99)
    await expect_error(service.verify_and_execute(user(), 100, "123456"), "PERMISSION_DENIED", 403)


async def test_verify_rejects_completed_transaction(service):
    service.transactions.get.return_value = transaction(status="SUCCESS")
    await expect_error(service.verify_and_execute(user(), 100, "123456"), "TRANSACTION_ALREADY_COMPLETED", 409)
    service.otp.verify.assert_not_awaited()


async def test_verify_rechecks_balance_under_lock(service):
    lock(service, source_balance="100")
    await expect_error(service.verify_and_execute(user(), 100, "123456"), "INSUFFICIENT_BALANCE", 409)
    service.accounts.set_balance.assert_not_awaited()
    service.session.commit.assert_not_awaited()


async def test_verify_version_conflict_does_not_commit(service):
    lock(service)
    service.accounts.set_balance.return_value = False
    await expect_error(service.verify_and_execute(user(), 100, "123456"), "VERSION_CONFLICT", 409)
    service.session.commit.assert_not_awaited()


async def test_verify_internal_transfer_moves_money_and_ledger(service):
    lock(service)
    completed = await service.verify_and_execute(user(), 100, "123456")
    assert completed.status == "SUCCESS"
    service.otp.verify.assert_awaited_once_with(user_id=10, purpose="TRANSFER", code="123456", transaction_id=100)
    service.accounts.lock_accounts.assert_awaited_once_with([1, 2])
    balances = [call.args[1] for call in service.accounts.set_balance.await_args_list]
    assert balances == [Decimal("800000"), Decimal("700000")]
    entries = [call.args for call in service.accounts.add_entry.await_args_list]
    assert entries == [
        (100, 1, "DEBIT", Decimal("200000"), Decimal("1000000"), Decimal("800000")),
        (100, 2, "CREDIT", Decimal("200000"), Decimal("500000"), Decimal("700000")),
    ]
    service.session.commit.assert_awaited_once()
    assert FakeNotificationService.all("emails")[0]["event_type"] == "TRANSFER_SUCCESS"
    assert [c.kwargs["action"] for c in service.audit.await_args_list] == ["TRANSFER_SUCCESS"]


async def test_verify_interbank_rejected_by_gateway_marks_failed(service, monkeypatch):
    service.transactions.get.return_value = transaction(
        transaction_type="INTERBANK_TRANSFER", destination_account_id=None, destination_bank_code="VCB",
    )
    service.accounts.lock_accounts.return_value = {1: account()}
    monkeypatch.setattr(InterbankGateway, "transfer", lambda self, **kw: {"success": False})
    result = await service.verify_and_execute(user(), 100, "123456")
    assert result.status == "FAILED"
    service.accounts.set_balance.assert_not_awaited()
    assert [c.kwargs["action"] for c in service.audit.await_args_list] == ["TRANSFER_FAILED"]


async def test_expose_otp_only_in_development():
    assert otp_cho_moi_truong_phat_trien("123456", "development") == "123456"
    assert otp_cho_moi_truong_phat_trien("123456", "production") is None
