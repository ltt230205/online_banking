from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class AuditRow:
    id: int
    user_id: int | None
    action: str
    resource_type: str
    resource_id: str | None
    created_at: datetime
