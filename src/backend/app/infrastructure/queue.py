"""Redis/RQ job queue. Optional by design: callers fall back to doing the work inline
(e-mail) or answer 503 (export jobs) when Redis or every worker is down, so money
movement never depends on the queue."""

from __future__ import annotations

import logging
import time

from redis import Redis
from redis.exceptions import RedisError
from rq import Queue, Retry, worker_registration

from app.core.config import settings


logger = logging.getLogger(__name__)
EMAIL_RETRY = Retry(max=3, interval=[10, 30, 60])
EXPORT_RETRY = Retry(max=2, interval=[15, 60])
BACKOFF_SECONDS = 30.0

_connection: Redis | None = None
_skip_until = 0.0


def connection() -> Redis:
    global _connection
    if _connection is None:
        # Short connect timeout: the request path checks the queue before falling back.
        _connection = Redis.from_url(settings.redis_url, socket_connect_timeout=0.3, socket_timeout=5)
    return _connection


def get_queue() -> Queue:
    return Queue(settings.queue_name, connection=connection())


def worker_available() -> bool:
    """True when the queue is enabled, Redis answers and at least one LIVE worker listens on our queue.

    The registry set keeps the names of killed workers until another worker cleans it up, so
    ``Worker.count`` is not enough: only a worker whose heartbeat key still exists is alive.
    """
    global _skip_until
    if not settings.queue_enabled or time.monotonic() < _skip_until:
        return False
    try:
        keys = worker_registration.get_keys(queue=get_queue(), connection=connection())
        return bool(keys) and connection().exists(*keys) > 0
    except (RedisError, OSError) as exc:
        _skip_until = time.monotonic() + BACKOFF_SECONDS
        logger.warning("Queue unavailable, working inline", extra={"error": type(exc).__name__})
        return False


def reset() -> None:
    """Forget the cached connection/backoff (tests switch Redis URL or queue name)."""
    global _connection, _skip_until
    _connection = None
    _skip_until = 0.0
