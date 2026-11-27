from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.sql import execute, query, query_one, scalar
from app.domain.models.notification import NotificationRow


class NotificationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_in_app(self, user_id: int, event_type: str, title: str, content: str) -> None:
        await execute(
            self.session,
            "INSERT INTO notifications(user_id, event_type, title, content) "
            "VALUES (:user_id, :event_type, :title, :content)",
            {"user_id": user_id, "event_type": event_type, "title": title, "content": content},
        )

    async def list_for_user(self, user_id: int, offset: int, limit: int, unread_only: bool) -> tuple[list[NotificationRow], int]:
        filters = " WHERE user_id=:user_id" + (" AND read_at IS NULL" if unread_only else "")
        params = {"user_id": user_id}
        total = int(await scalar(self.session, "SELECT COUNT(*) FROM notifications" + filters, params) or 0)
        rows = await query(
            self.session,
            "SELECT * FROM notifications" + filters + " ORDER BY created_at DESC, id DESC OFFSET :offset LIMIT :limit",
            {**params, "offset": offset, "limit": limit}, NotificationRow,
        )
        return rows, total

    async def unread_count(self, user_id: int) -> int:
        return int(await scalar(self.session, "SELECT COUNT(*) FROM notifications WHERE user_id=:user_id AND read_at IS NULL",
                                {"user_id": user_id}) or 0)

    async def mark_read(self, notification_id: int, user_id: int, at: datetime) -> NotificationRow | None:
        """Owner-scoped; keeps the first read time if already read."""
        return await query_one(
            self.session,
            "UPDATE notifications SET read_at=COALESCE(read_at, :at) WHERE id=:id AND user_id=:user_id RETURNING *",
            {"id": notification_id, "user_id": user_id, "at": at}, NotificationRow,
        )

    async def mark_all_read(self, user_id: int, at: datetime) -> int:
        result = await execute(
            self.session, "UPDATE notifications SET read_at=:at WHERE user_id=:user_id AND read_at IS NULL",
            {"user_id": user_id, "at": at},
        )
        return result.rowcount or 0
