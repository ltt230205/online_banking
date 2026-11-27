from datetime import datetime

from pydantic import BaseModel, ConfigDict, computed_field

from app.application.schemas.common import Page


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_type: str
    title: str
    content: str
    created_at: datetime
    read_at: datetime | None

    @computed_field
    @property
    def is_read(self) -> bool:
        return self.read_at is not None


class NotificationPage(Page[NotificationResponse]):
    unread_count: int


class ReadAllResponse(BaseModel):
    marked_read: int
    unread_count: int
