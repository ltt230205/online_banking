"""Best-effort Redis cache for read models (dataclass rows).

The API must keep working when Redis is down: every Redis call has a 200 ms timeout,
errors are logged once and Redis is skipped for ``BACKOFF_SECONDS`` before retrying.
Cached values are JSON; Decimal/date fields are rebuilt from the row type hints.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import asdict, fields, is_dataclass
from datetime import date, datetime
from decimal import Decimal
import json
import logging
import time
from typing import Any, TypeVar, get_type_hints

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.config import settings


logger = logging.getLogger(__name__)
T = TypeVar("T")
BACKOFF_SECONDS = 30.0
TIMEOUT_SECONDS = 0.2

CATALOG_TTL_SECONDS = 3600
CUSTOMER_REPORT_TTL_SECONDS = 60
ADMIN_REPORT_TTL_SECONDS = 30
CUSTOMER_REPORTS = ("summary", "expenses-by-category", "monthly-expenses")


def _json_default(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    raise TypeError(f"Cannot cache {type(value).__name__}")


def _rebuild(row_type: type[T], data: dict[str, Any]) -> T:
    hints = get_type_hints(row_type)
    values: dict[str, Any] = {}
    for field in fields(row_type):
        value = data[field.name]
        hint = hints[field.name]
        if value is not None and (hint is Decimal or Decimal in getattr(hint, "__args__", ())):
            value = Decimal(value)
        elif value is not None and (hint is datetime or datetime in getattr(hint, "__args__", ())):
            value = datetime.fromisoformat(value)
        elif value is not None and (hint is date or date in getattr(hint, "__args__", ())):
            value = date.fromisoformat(value)
        values[field.name] = value
    return row_type(**values)


class Cache:
    def __init__(self) -> None:
        self._client: Redis | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._skip_until = 0.0

    @property
    def enabled(self) -> bool:
        return settings.cache_enabled and time.monotonic() >= self._skip_until

    def key(self, *parts: object) -> str:
        return ":".join([settings.cache_prefix, *map(str, parts)])

    def _redis(self) -> Redis:
        loop = asyncio.get_running_loop()
        # redis.asyncio connections belong to one event loop (tests create several).
        if self._client is None or self._loop is not loop:
            self._client = Redis.from_url(
                settings.redis_url, socket_connect_timeout=TIMEOUT_SECONDS, socket_timeout=TIMEOUT_SECONDS,
                retry_on_timeout=False,
            )
            self._loop = loop
        return self._client

    def _failed(self, operation: str, exc: Exception) -> None:
        self._skip_until = time.monotonic() + BACKOFF_SECONDS
        logger.warning("Redis unavailable, cache bypassed", extra={"operation": operation, "error": type(exc).__name__,
                                                                    "retry_after_s": BACKOFF_SECONDS})

    async def get(self, key: str) -> Any | None:
        if not self.enabled:
            return None
        try:
            raw = await self._redis().get(key)
        except (RedisError, OSError) as exc:
            self._failed("get", exc)
            return None
        return json.loads(raw) if raw is not None else None

    async def set(self, key: str, value: Any, ttl: int) -> None:
        if not self.enabled:
            return
        try:
            await self._redis().set(key, json.dumps(value, default=_json_default, ensure_ascii=False), ex=ttl)
        except (RedisError, OSError) as exc:
            self._failed("set", exc)

    async def delete(self, *keys: str) -> None:
        if not keys or not self.enabled:
            return
        try:
            await self._redis().delete(*keys)
        except (RedisError, OSError) as exc:
            self._failed("delete", exc)

    async def remember_row(self, key: str, ttl: int, row_type: type[T], loader: Callable[[], Awaitable[T]]) -> T:
        cached = await self.get(key)
        if cached is not None:
            return _rebuild(row_type, cached)
        value = await loader()
        if value is not None and is_dataclass(value):
            await self.set(key, asdict(value), ttl)
        return value

    async def remember_rows(self, key: str, ttl: int, row_type: type[T], loader: Callable[[], Awaitable[list[T]]]) -> list[T]:
        cached = await self.get(key)
        if cached is not None:
            return [_rebuild(row_type, item) for item in cached]
        values = await loader()
        await self.set(key, [asdict(value) for value in values], ttl)
        return values

    async def remember_json(self, key: str, ttl: int, loader: Callable[[], Awaitable[dict]]) -> dict:
        cached = await self.get(key)
        if cached is not None:
            return cached
        value = await loader()
        await self.set(key, value, ttl)
        return value

    def reset_backoff(self) -> None:
        self._skip_until = 0.0


cache = Cache()


def customer_report_key(customer_id: int, report: str) -> str:
    return cache.key("report", "customer", customer_id, report)


def admin_report_key() -> str:
    return cache.key("report", "admin", "transactions")


async def invalidate_reports(*customer_ids: int | None) -> None:
    """Drop cached reports after a SUCCESS transaction (both ends of a transfer + the admin report)."""
    keys = [customer_report_key(cid, report) for cid in {c for c in customer_ids if c} for report in CUSTOMER_REPORTS]
    await cache.delete(*keys, admin_report_key())
