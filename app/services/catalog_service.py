from dataclasses import asdict

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.cache import CATALOG_TTL_SECONDS, cache
from app.repositories.catalog_repository import CatalogRepository
from app.services.transfer_service import TransferService


# Values mirror the CHECK constraints of the schema; tests/integration/test_security_cache.py
# compares them with pg_constraint so a migration cannot silently drift from this list.
TRANSACTION_TYPES = ("DEPOSIT", "WITHDRAWAL", "INTERNAL_TRANSFER", "INTERBANK_TRANSFER", "BILL_PAYMENT", "FEE", "REVERSAL")
TRANSACTION_STATUSES = ("PENDING", "OTP_REQUIRED", "PROCESSING", "SUCCESS", "FAILED", "CANCELLED")
SERVICE_TYPES = ("ELECTRICITY", "WATER", "INTERNET", "PHONE")
INVOICE_STATUSES = ("UNPAID", "PENDING", "PAID", "OVERDUE", "CANCELLED")
ACCOUNT_TYPES = ("CHECKING", "SAVINGS")
KYC_STATUSES = ("NOT_SUBMITTED", "PENDING", "VERIFIED", "REJECTED")
# Interbank codes are served by the mock gateway; any other code is also accepted by the API.
EXTERNAL_BANKS = (("VCB", "Vietcombank"), ("TCB", "Techcombank"), ("ACB", "ACB"), ("MBB", "MB Bank"), ("BIDV", "BIDV"))


class CatalogService:
    def __init__(self, session: AsyncSession) -> None:
        self.catalogs = CatalogRepository(session)

    async def get(self) -> dict:
        return await cache.remember_json(cache.key("catalog", "v1"), CATALOG_TTL_SECONDS, self._load)

    async def _load(self) -> dict:
        internal = [{"code": code, "name": "Online Banking (nội bộ)", "internal": True}
                    for code in sorted(TransferService.INTERNAL_BANK_CODES)]
        external = [{"code": code, "name": name, "internal": False} for code, name in EXTERNAL_BANKS]
        return {
            "banks": internal + external,
            "invoice_providers": [asdict(row) for row in await self.catalogs.invoice_providers()],
            "service_types": list(SERVICE_TYPES),
            "invoice_statuses": list(INVOICE_STATUSES),
            "transaction_types": list(TRANSACTION_TYPES),
            "transaction_statuses": list(TRANSACTION_STATUSES),
            "account_types": list(ACCOUNT_TYPES),
            "kyc_statuses": list(KYC_STATUSES),
        }
