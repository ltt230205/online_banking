from app.domain.models.audit_log import AuditRow
from app.domain.ports.repositories import KhoNhatKy


class XemNhatKy:
    def __init__(self, audits: KhoNhatKy) -> None:
        self.audits = audits

    async def thuc_hien(self, page: int, page_size: int) -> list[AuditRow]:
        return await self.audits.list((page - 1) * page_size, page_size)
