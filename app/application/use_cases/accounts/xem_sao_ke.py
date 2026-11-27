from datetime import datetime

from app.application.schemas.tai_khoan import StatementResponse
from app.application.services.sao_ke import LapSaoKe
from app.domain.models.nguoi_dung import UserRow


class XemSaoKe:
    def __init__(self, sao_ke: LapSaoKe) -> None:
        self.sao_ke = sao_ke

    async def thuc_hien(self, account_id: int, user: UserRow, from_date: datetime, to_date: datetime) -> StatementResponse:
        return await self.sao_ke.lap(account_id, user, from_date, to_date)
