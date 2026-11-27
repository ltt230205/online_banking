from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.repositories.rows import UserRow
from app.schemas.job import JobCreateRequest, JobResponse
from app.services.job_service import JobService


router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.post("", response_model=JobResponse, status_code=202)
async def create_job(data: JobCreateRequest, user: UserRow = Depends(get_current_user),
                     session: AsyncSession = Depends(get_db)) -> dict:
    """Queue a large export (up to 100,000 rows) for the background worker. 503 if no worker runs."""
    service = JobService(session)
    return service.describe(await service.create(user, data))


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
    service = JobService(session)
    job = await service.get(user, job_id)
    return service.file(job).response() if download else service.describe(job)
