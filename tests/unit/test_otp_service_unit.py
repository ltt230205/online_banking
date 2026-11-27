from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.application.services.otp import DichVuOtp
from app.domain.errors import AppError
from app.infrastructure.security import credentials
from app.infrastructure.security.credentials import hash_otp
from unit_builders import fake_session, otp


pytestmark = pytest.mark.anyio


@pytest.fixture
def service():
    otps = MagicMock(create=AsyncMock(), latest_unconsumed=AsyncMock(), increment_failed=AsyncMock(), consume=AsyncMock())
    svc = DichVuOtp(fake_session(), otps, credentials)
    return svc


async def expect_error(coro, code: str, message: str | None = None) -> None:
    with pytest.raises(AppError) as error:
        await coro
    assert error.value.code == code
    if message:
        assert error.value.message == message


async def test_create_stores_only_hash_with_five_minute_expiry(service):
    before = datetime.now(UTC)
    code = await service.create(user_id=10, purpose="TRANSFER", transaction_id=100)
    assert len(code) == 6 and code.isdigit()
    kwargs = service.otps.create.await_args.kwargs
    assert kwargs["code_hash"] == hash_otp(code) and code not in kwargs["code_hash"]
    assert timedelta(minutes=4, seconds=59) < kwargs["expires_at"] - before <= timedelta(minutes=5, seconds=1)
    assert (kwargs["transaction_id"], kwargs["payment_id"]) == (100, None)


async def test_verify_without_pending_code(service):
    service.otps.latest_unconsumed.return_value = None
    await expect_error(service.verify(user_id=10, purpose="TRANSFER", code="123456", transaction_id=100), "INVALID_OTP")


async def test_verify_expired_code(service):
    service.otps.latest_unconsumed.return_value = otp(code_hash=hash_otp("123456"),
                                                      expires_at=datetime.now(UTC) - timedelta(seconds=1))
    await expect_error(service.verify(user_id=10, purpose="TRANSFER", code="123456", transaction_id=100), "OTP_EXPIRED")


async def test_verify_attempt_limit(service):
    service.otps.latest_unconsumed.return_value = otp(code_hash=hash_otp("123456"), failed_attempts=5)
    await expect_error(service.verify(user_id=10, purpose="TRANSFER", code="123456", transaction_id=100),
                       "INVALID_OTP", "OTP attempt limit exceeded")
    service.otps.consume.assert_not_awaited()


async def test_wrong_code_counts_attempt_and_commits(service):
    service.otps.latest_unconsumed.return_value = otp(code_hash=hash_otp("123456"))
    await expect_error(service.verify(user_id=10, purpose="TRANSFER", code="000000", transaction_id=100), "INVALID_OTP")
    service.otps.increment_failed.assert_awaited_once_with(1)
    service.phien.commit.assert_awaited_once()
    service.otps.consume.assert_not_awaited()


async def test_correct_code_is_consumed_without_commit(service):
    service.otps.latest_unconsumed.return_value = otp(code_hash=hash_otp("123456"))
    result = await service.verify(user_id=10, purpose="TRANSFER", code="123456", transaction_id=100)
    assert result.id == 1
    service.otps.consume.assert_awaited_once()
    service.phien.commit.assert_not_awaited()  # the financial transaction commits it
