from datetime import datetime

from app.application.services.khach_hang_hien_tai import HoSoKhachHang
from app.domain.models.giao_dich import TransactionRow
from app.domain.models.nguoi_dung import UserRow
from app.domain.ports.kho_du_lieu import KhoGiaoDich


class LietKeGiaoDich:
    def __init__(self, transactions: KhoGiaoDich, ho_so: HoSoKhachHang) -> None:
        self.transactions = transactions
        self.ho_so = ho_so

    async def thuc_hien(self, *, user: UserRow, page: int, page_size: int, transaction_type: str | None,
                        status: str | None, from_date: datetime | None, to_date: datetime | None,
                        q: str | None = None, sort: str | None = None) -> tuple[list[TransactionRow], int]:
        customer_id = None
        if user.role_name == "CUSTOMER":
            customer_id = (await self.ho_so.lay(user.id)).id
        return await self.transactions.list(
            customer_id=customer_id, page=page, page_size=page_size, transaction_type=transaction_type,
            status=status, from_date=from_date, to_date=to_date, q=q, sort=sort,
        )
