from dataclasses import asdict

from app.application.services.invoice_creation import CATALOG_KEY_PARTS
from app.domain.policies.transfer import INTERNAL_BANK_CODES
from app.domain.policies.catalog import (
    ACCOUNT_TYPES, EXTERNAL_BANKS, INVOICE_STATUSES, KYC_STATUSES, SERVICE_TYPES, TRANSACTION_STATUSES, TRANSACTION_TYPES,
)
from app.domain.ports.external_services import BoNhoDem
from app.domain.ports.repositories import KhoDanhMuc


CATALOG_TTL_SECONDS = 3600


class XemDanhMuc:
    def __init__(self, catalogs: KhoDanhMuc, cache: BoNhoDem) -> None:
        self.catalogs = catalogs
        self.cache = cache

    async def thuc_hien(self) -> dict:
        return await self.cache.remember_json(self.cache.key(*CATALOG_KEY_PARTS), CATALOG_TTL_SECONDS, self._load)

    async def _load(self) -> dict:
        internal = [{"code": code, "name": "Online Banking (nội bộ)", "internal": True}
                    for code in sorted(INTERNAL_BANK_CODES)]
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
