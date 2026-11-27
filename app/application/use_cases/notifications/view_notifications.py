from app.domain.models.notification import NotificationRow
from app.domain.ports.repositories import KhoThongBao


class XemThongBao:
    def __init__(self, notifications: KhoThongBao) -> None:
        self.notifications = notifications

    async def thuc_hien(self, user_id: int, page: int, page_size: int,
                        unread_only: bool) -> tuple[list[NotificationRow], int, int]:
        rows, total = await self.notifications.list_for_user(user_id, (page - 1) * page_size, page_size, unread_only)
        unread = total if unread_only else await self.notifications.unread_count(user_id)
        return rows, total, unread
