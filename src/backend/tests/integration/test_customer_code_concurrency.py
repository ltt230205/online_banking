"""Two registrations running at the same time must not receive the same customer code."""

import asyncio
from datetime import date

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.infrastructure.persistence.repositories.customer_repository import CustomerRepository
from app.infrastructure.persistence.repositories.user_repository import UserRepository


async def _create_customer(session, number: int, code: str) -> None:
    users = UserRepository(session)
    role = await users.get_role("CUSTOMER")
    user = await users.create(role.id, f"race{number}", f"race{number}@bank.local", "unused-hash")
    await CustomerRepository(session).create(
        user.id, code, f"Race {number}", date(2000, 1, 1), f"07920000999{number}", f"090999999{number}", None,
    )


async def _race() -> tuple[bool, str, str]:
    engine = create_async_engine(settings.database_url, poolclass=NullPool, hide_parameters=True)
    sessions = async_sessionmaker(bind=engine, expire_on_commit=False)
    try:
        async with sessions() as first, sessions() as second:
            first_code = await CustomerRepository(first).next_code()
            await _create_customer(first, 1, first_code)  # not committed yet

            pending = asyncio.create_task(CustomerRepository(second).next_code())
            done, _ = await asyncio.wait({pending}, timeout=0.5)
            waited = not done

            await first.commit()
            second_code = await asyncio.wait_for(pending, timeout=5)
            await _create_customer(second, 2, second_code)
            await second.commit()
            return waited, first_code, second_code
    finally:
        await engine.dispose()


def test_concurrent_registrations_get_distinct_codes():
    waited, first_code, second_code = asyncio.run(_race())
    assert waited, "second registration must wait until the first one commits"
    assert first_code != second_code
