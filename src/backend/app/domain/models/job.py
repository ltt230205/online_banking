from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class CongViec:
    """Trạng thái một job xuất file. ``result`` chỉ có khi job đã ``finished``."""

    id: str
    owner_id: int | None
    kind: str | None
    format: str | None
    status: str
    created_at: datetime | None
    started_at: datetime | None
    ended_at: datetime | None
    result: dict[str, Any] | None
