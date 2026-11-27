from datetime import UTC, datetime

from app.domain.ports.common import PhienGiaoDich
from app.domain.ports.repositories import KhoThongBao


class DanhDauTatCaDaDoc:
    def __init__(self, phien: PhienGiaoDich, notifications: KhoThongBao) -> None:
        self.phien = phien
        self.notifications = notifications

    async def thuc_hien(self, user_id: int) -> int:
        count = await self.notifications.mark_all_read(user_id, datetime.now(UTC))
        await self.phien.commit()
        return count
