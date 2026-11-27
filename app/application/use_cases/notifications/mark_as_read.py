from datetime import UTC, datetime

from app.domain.errors import not_found
from app.domain.models.notification import NotificationRow
from app.domain.ports.common import PhienGiaoDich
from app.domain.ports.repositories import KhoThongBao


class DanhDauDaDoc:
    def __init__(self, phien: PhienGiaoDich, notifications: KhoThongBao) -> None:
        self.phien = phien
        self.notifications = notifications

    async def thuc_hien(self, user_id: int, notification_id: int) -> NotificationRow:
        row = await self.notifications.mark_read(notification_id, user_id, datetime.now(UTC))
        if row is None:
            raise not_found("NOTIFICATION_NOT_FOUND", "Notification not found")
        await self.phien.commit()
        return row
