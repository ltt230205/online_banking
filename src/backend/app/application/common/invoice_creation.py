"""Ghi một hóa đơn mới; dùng cho tạo đơn lẻ và nhập theo file."""

from app.application.schemas.invoice import InvoiceCreateRequest
from app.domain.models.invoice import InvoiceRow
from app.domain.ports.external_services import BoNhoDem
from app.domain.ports.repositories import KhoHoaDon


CATALOG_KEY_PARTS = ("catalog", "v1")


async def ghi_hoa_don(billing: KhoHoaDon, customer_id: int, code: str, data: InvoiceCreateRequest) -> InvoiceRow:
    return await billing.create_invoice(
        customer_id=customer_id, invoice_code=code, provider_code=data.provider_code, service_type=data.service_type,
        customer_reference=data.customer_reference, billing_period=data.billing_period, amount=data.amount,
        currency=data.currency, due_date=data.due_date,
    )


async def xoa_cache_danh_muc(cache: BoNhoDem) -> None:
    """The provider list may change."""
    await cache.delete(cache.key(*CATALOG_KEY_PARTS))
