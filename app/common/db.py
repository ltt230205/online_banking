"""Call stored routines. All values are bound parameters, never SQL fragments."""

from dataclasses import fields
from typing import Any, Mapping, TypeVar

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


T = TypeVar("T")


def _map(row_type: type[T], row: Mapping[str, Any]) -> T:
    return row_type(**{field.name: row[field.name] for field in fields(row_type) if field.name in row})


async def query(session: AsyncSession, sql: str, params: Mapping[str, Any], row_type: type[T]) -> list[T]:
    result = await session.execute(text(sql), dict(params))
    return [_map(row_type, row) for row in result.mappings().all()]


async def query_one(session: AsyncSession, sql: str, params: Mapping[str, Any], row_type: type[T]) -> T | None:
    result = await session.execute(text(sql), dict(params))
    row = result.mappings().first()
    return _map(row_type, row) if row is not None else None


async def scalar(session: AsyncSession, sql: str, params: Mapping[str, Any] | None = None) -> Any:
    result = await session.execute(text(sql), dict(params or {}))
    return result.scalar()


async def execute(session: AsyncSession, sql: str, params: Mapping[str, Any] | None = None) -> Any:
    return await session.execute(text(sql), dict(params or {}))
