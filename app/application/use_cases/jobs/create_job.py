from app.application.schemas.job import JobCreateRequest
from app.application.services.audit_log import GhiNhatKy
from app.domain.errors import AppError, forbidden
from app.domain.models.job import CongViec
from app.domain.models.user import UserRow
from app.domain.policies.job import KIND_RULES
from app.domain.ports.common import PhienGiaoDich
from app.domain.ports.external_services import HangDoiXuatFile


class TaoCongViec:
    def __init__(self, phien: PhienGiaoDich, hang_doi: HangDoiXuatFile, nhat_ky: GhiNhatKy) -> None:
        self.phien = phien
        self.hang_doi = hang_doi
        self.nhat_ky = nhat_ky

    async def thuc_hien(self, user: UserRow, data: JobCreateRequest) -> CongViec:
        roles, formats = KIND_RULES[data.kind]
        if user.role_name not in roles:
            raise forbidden()
        if data.format not in formats:
            raise AppError("UNSUPPORTED_FORMAT", f"{data.kind} supports: {', '.join(sorted(formats))}", 422)
        job = await self.hang_doi.tao(data.kind, data.format, data.filters.model_dump(mode="json"), user.id)
        if job is None:
            raise AppError("QUEUE_UNAVAILABLE", "No background worker is running; use format= on the list endpoint instead", 503)
        await self.nhat_ky.ghi(user_id=user.id, action="EXPORT_JOB_CREATED", resource_type="jobs", resource_id=job.id,
                               after={"kind": data.kind, "format": data.format})
        await self.phien.commit()
        return job
