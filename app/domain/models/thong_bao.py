from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class NotificationRow:
    id: int
    user_id: int
    event_type: str
    title: str
    content: str
    created_at: datetime
    read_at: datetime | None
