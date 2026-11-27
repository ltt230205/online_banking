from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.di.ket_noi import KetNoi
from app.infrastructure.http.phu_thuoc import get_current_user, get_db
from app.domain.models.nguoi_dung import UserRow
from app.application.schemas.cong_viec import JobCreateRequest, JobResponse
from app.application.services.mo_ta_cong_viec import mo_ta_cong_viec
from app.application.use_cases.jobs.tai_file_cong_viec import tai_file_cong_viec
from app.config import settings
from app.infrastructure.http.phan_hoi_tep import tra_tep


router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.post("", response_model=JobResponse, status_code=202)
async def create_job(data: JobCreateRequest, user: UserRow = Depends(get_current_user),
                     session: AsyncSession = Depends(get_db)) -> dict:
    """Queue a large export (up to 100,000 rows) for the background worker. 503 if no worker runs."""
    job = await KetNoi(session).tao_cong_viec().thuc_hien(user, data)
    return mo_ta_cong_viec(job, settings.job_result_ttl_seconds)


@router.get("/{job_id}", response_model=JobResponse,
            responses={200: {"content": {"application/json": {}, "text/csv": {}, "application/pdf": {},
                                         "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {}}}})
async def get_job(
    job_id: str = Path(pattern=r"^[A-Za-z0-9-]{1,64}$"),
    download: bool = Query(False, description="true: return the produced file once the job has finished"),
    user: UserRow = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
):
    """Status of the caller's job (ADMIN: any job). Files are kept for JOB_RESULT_TTL_SECONDS."""
    job = await KetNoi(session).xem_cong_viec().thuc_hien(user, job_id)
    if download:
        return tra_tep(tai_file_cong_viec(job))
    return mo_ta_cong_viec(job, settings.job_result_ttl_seconds)
