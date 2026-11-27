from app.application.services.khach_hang_hien_tai import HoSoKhachHang
from app.domain.loi import forbidden, not_found
from app.domain.models.hoa_don import InvoiceRow
from app.domain.models.nguoi_dung import UserRow
from app.domain.ports.kho_du_lieu import KhoHoaDon


class XemHoaDon:
    def __init__(self, ho_so: HoSoKhachHang, billing: KhoHoaDon) -> None:
        self.ho_so = ho_so
        self.billing = billing

    async def thuc_hien(self, user: UserRow, invoice_id: int) -> InvoiceRow:
        customer = await self.ho_so.lay(user.id)
        invoice = await self.billing.get_invoice(invoice_id)
        if invoice is None:
            raise not_found("INVOICE_NOT_FOUND", "Invoice not found")
        if invoice.customer_id != customer.id:
            raise forbidden()
        return invoice
