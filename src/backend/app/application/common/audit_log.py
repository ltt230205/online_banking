from typing import Any

from app.domain.policies.audit_log import redact
from app.domain.ports.repositories import KhoNhatKy


class GhiNhatKy:
    def __init__(self, audits: KhoNhatKy) -> None:
        self.audits = audits

    async def ghi(self, *, user_id: int | None, action: str, resource_type: str, resource_id: int | str | None,
                  before: dict[str, Any] | None = None, after: dict[str, Any] | None = None) -> None:
        await self.audits.create(
            user_id=user_id, action=action, resource_type=resource_type, resource_id=resource_id,
            before=redact(before), after=redact(after),
        )
