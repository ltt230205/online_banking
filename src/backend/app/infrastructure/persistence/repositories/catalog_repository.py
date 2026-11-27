from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.sql import query
from app.domain.models.invoice import InvoiceProviderRow


class CatalogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def invoice_providers(self) -> list[InvoiceProviderRow]:
        return await query(
            self.session,
            "SELECT provider_code, service_type, count(*) AS invoice_count FROM invoices WHERE is_deleted=false "
            "GROUP BY provider_code, service_type ORDER BY service_type, provider_code",
            {}, InvoiceProviderRow,
        )
