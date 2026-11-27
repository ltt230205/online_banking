from app.application.services.current_customer import HoSoKhachHang
from app.domain.models.invoice import InvoiceRow
from app.domain.models.user import UserRow
from app.domain.ports.repositories import KhoHoaDon


class LietKeHoaDon:
    def __init__(self, ho_so: HoSoKhachHang, billing: KhoHoaDon) -> None:
        self.ho_so = ho_so
        self.billing = billing

    async def thuc_hien(self, user: UserRow, *, page: int = 1, page_size: int = 20, status: str | None = None,
                        q: str | None = None, sort: str | None = None) -> tuple[list[InvoiceRow], int]:
        customer = await self.ho_so.lay(user.id)
        return await self.billing.list_invoices(customer.id, (page - 1) * page_size, page_size, status, q, sort)
