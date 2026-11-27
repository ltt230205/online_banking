from app.domain.models.customer import CustomerRow
from app.domain.policies.masking import mask_customer
from app.domain.ports.repositories import KhoKhachHang


class LietKeKhachHang:
    """Danh sách cho nhân viên: CCCD và điện thoại luôn được che."""

    def __init__(self, customers: KhoKhachHang) -> None:
        self.customers = customers

    async def thuc_hien(self, *, page: int, page_size: int, kyc_status: str | None, q: str | None,
                        sort: str | None) -> tuple[list[CustomerRow], int]:
        rows, total = await self.customers.list((page - 1) * page_size, page_size, kyc_status, q, sort)
        return [mask_customer(row) for row in rows], total
