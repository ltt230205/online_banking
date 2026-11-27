from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.application.services.khach_hang_hien_tai import HoSoKhachHang
from app.application.use_cases.payments.tao_thanh_toan import TaoThanhToan
from app.application.use_cases.payments.xac_nhan_thanh_toan import XacNhanThanhToan
from app.domain.loi import AppError
from unit_builders import (
    FakeNotificationService, account, customer, fake_session, invoice, payment, transaction, user, with_balance,
)


pytestmark = pytest.mark.anyio


@pytest.fixture
def service():
    FakeNotificationService.instances = []
    session = fake_session()
    customers = MagicMock(get_by_user_id=AsyncMock(return_value=customer()))
    accounts = MagicMock(
        get=AsyncMock(return_value=account()), lock_accounts=AsyncMock(return_value={1: account()}),
        set_balance=AsyncMock(return_value=True), add_entry=AsyncMock(),
    )
    billing = MagicMock(
        get_invoice=AsyncMock(return_value=invoice()), get_payment=AsyncMock(return_value=payment()),
        create_payment=AsyncMock(return_value=payment()),
        complete_payment=AsyncMock(return_value=payment(status="SUCCESS")),
        mark_invoice_paid=AsyncMock(return_value=True),
    )
    transactions = MagicMock(create=AsyncMock(return_value=transaction(transaction_type="BILL_PAYMENT")),
                             set_status=AsyncMock())
    otp = MagicMock(create=AsyncMock(return_value="654321"), verify=AsyncMock())
    nhat_ky = MagicMock(ghi=AsyncMock())
    common = (session, HoSoKhachHang(customers), accounts, billing, transactions, otp, nhat_ky,
              FakeNotificationService(session))
    return SimpleNamespace(
        session=session, accounts=accounts, billing=billing, transactions=transactions, otp=otp,
        create=TaoThanhToan(*common).thuc_hien,
        verify_and_execute=XacNhanThanhToan(*common, MagicMock(delete=AsyncMock(), key=lambda *p: ":".join(map(str, p)))).thuc_hien,
    )


async def expect_error(coro, code: str, status: int) -> None:
    with pytest.raises(AppError) as error:
        await coro
    assert (error.value.code, error.value.status_code) == (code, status)


async def test_create_hides_other_customers_invoice(service):
    service.billing.get_invoice.return_value = invoice(customer_id=99)
    await expect_error(service.create(user(), 7, 1), "INVOICE_NOT_FOUND", 404)


async def test_create_rejects_paid_invoice(service):
    service.billing.get_invoice.return_value = invoice(status="PAID")
    await expect_error(service.create(user(), 7, 1), "INVOICE_ALREADY_PAID", 409)


async def test_create_rejects_cancelled_invoice(service):
    service.billing.get_invoice.return_value = invoice(status="CANCELLED")
    await expect_error(service.create(user(), 7, 1), "INVOICE_NOT_PAYABLE", 409)


async def test_create_rejects_insufficient_balance(service):
    service.accounts.get.return_value = with_balance(account(), "1000")
    await expect_error(service.create(user(), 7, 1), "INSUFFICIENT_BALANCE", 409)


async def test_create_uses_invoice_amount_and_sends_otp(service):
    created, code = await service.create(user(), 7, 1)
    assert (created.status, code) == ("PENDING", "654321")
    kwargs = service.transactions.create.await_args.kwargs
    assert kwargs["kind"] == "BILL_PAYMENT" and kwargs["amount"] == Decimal("300000")
    service.otp.create.assert_awaited_once_with(user_id=10, purpose="BILL_PAYMENT", payment_id=5)
    service.session.commit.assert_awaited_once()
    assert FakeNotificationService.all("otps")[0]["purpose"] == "BILL_PAYMENT"


async def test_verify_rejects_completed_payment(service):
    service.billing.get_payment.return_value = payment(status="SUCCESS")
    await expect_error(service.verify_and_execute(user(), 5, "654321"), "PAYMENT_ALREADY_COMPLETED", 409)


async def test_verify_rejects_invoice_paid_concurrently(service):
    service.billing.get_invoice.side_effect = [invoice(), invoice(status="PAID")]
    await expect_error(service.verify_and_execute(user(), 5, "654321"), "INVOICE_ALREADY_PAID", 409)
    service.accounts.set_balance.assert_not_awaited()


async def test_verify_invoice_version_conflict(service):
    service.billing.mark_invoice_paid.return_value = False
    await expect_error(service.verify_and_execute(user(), 5, "654321"), "VERSION_CONFLICT", 409)
    service.session.commit.assert_not_awaited()


async def test_verify_debits_and_marks_invoice_paid(service):
    completed = await service.verify_and_execute(user(), 5, "654321")
    assert completed.status == "SUCCESS"
    service.accounts.add_entry.assert_awaited_once_with(
        100, 1, "DEBIT", Decimal("300000"), Decimal("1000000"), Decimal("700000"),
    )
    service.transactions.set_status.assert_awaited_once()
    assert service.transactions.set_status.await_args.args[:2] == (100, "SUCCESS")
    service.billing.mark_invoice_paid.assert_awaited_once()
    service.session.commit.assert_awaited_once()
    assert FakeNotificationService.all("emails")[0]["event_type"] == "PAYMENT_SUCCESS"
