from app.domain.loi import AppError, not_found
from app.domain.models.cong_viec import CongViec
from app.domain.models.nguoi_dung import UserRow
from app.domain.ports.dich_vu_ngoai import HangDoiXuatFile


class XemCongViec:
    def __init__(self, hang_doi: HangDoiXuatFile) -> None:
        self.hang_doi = hang_doi

    async def thuc_hien(self, user: UserRow, job_id: str) -> CongViec:
        try:
            job = await self.hang_doi.lay(job_id)
        except Exception as exc:  # noqa: BLE001 - Redis down
            raise AppError("QUEUE_UNAVAILABLE", "Job store is unavailable", 503) from exc
        # Unknown, expired and other users' jobs look the same.
        if job is None or job.owner_id is None or (job.owner_id != user.id and user.role_name != "ADMIN"):
            raise not_found("JOB_NOT_FOUND", "Job not found or expired")
        return job
