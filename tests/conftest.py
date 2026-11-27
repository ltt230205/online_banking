"""Shared pytest configuration. Database fixtures live in tests/integration/conftest.py."""

import os
from pathlib import Path

import pytest


# Tests must not depend on (or pollute) a developer's Redis: cache and rate limiting are
# off by default; dedicated tests switch them on with an isolated key prefix/storage.
os.environ.setdefault("CACHE_ENABLED", "false")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
os.environ.setdefault("RATE_LIMIT_STORAGE_URI", "memory://")
os.environ.setdefault("CACHE_PREFIX", "ob-test")
# A running docker worker listens on "default"; tests never enqueue there.
os.environ.setdefault("QUEUE_ENABLED", "false")
os.environ.setdefault("QUEUE_NAME", "ob-test")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    for item in items:
        parts = Path(str(item.path)).parts
        if "unit" in parts:
            item.add_marker(pytest.mark.unit)
        elif "integration" in parts:
            item.add_marker(pytest.mark.integration)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"
