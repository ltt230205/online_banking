import secrets

from app.application.schemas.hoa_don import InvoiceCreateRequest
from app.application.services.hoa_don_moi import ghi_hoa_don, xoa_cache_danh_muc
from app.application.services.nhat_ky import GhiNhatKy
from app.domain.loi import conflict, not_found
from app.domain.models.hoa_don import InvoiceRow
from app.domain.ports.chung import PhienGiaoDich
from app.domain.ports.dich_vu_ngoai import BoNhoDem
from app.domain.ports.kho_du_lieu import KhoHoaDon, KhoKhachHang


class TaoHoaDon:
    def __init__(self, phien: PhienGiaoDich, customers: KhoKhachHang, billing: KhoHoaDon, nhat_ky: GhiNhatKy,
                 cache: BoNhoDem) -> None:
        self.phien = phien
        self.customers = customers
        self.billing = billing
        self.nhat_ky = nhat_ky
        self.cache = cache

    async def thuc_hien(self, data: InvoiceCreateRequest, actor_id: int) -> InvoiceRow:
        customer = (await self.customers.get_by_codes([data.customer_code])).get(data.customer_code)
        if customer is None:
            raise not_found("CUSTOMER_NOT_FOUND", "Customer not found")
        code = data.invoice_code or f"INV-{data.due_date:%Y%m}-{secrets.token_hex(5).upper()}"
        if await self.billing.existing_invoice_codes([code]):
            raise conflict("INVOICE_CODE_EXISTS", "Invoice code already exists")
        invoice = await ghi_hoa_don(self.billing, customer.id, code, data)
        await self.nhat_ky.ghi(user_id=actor_id, action="INVOICE_CREATED", resource_type="invoices",
                               resource_id=invoice.id, after={"invoice_code": code, "amount": str(data.amount)})
        await self.phien.commit()
        await xoa_cache_danh_muc(self.cache)
        return invoice
