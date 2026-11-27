from app.domain.loi import AppError
from app.domain.models.cong_viec import CongViec
from app.domain.models.tai_lieu import ExportFile


def tai_file_cong_viec(job: CongViec) -> ExportFile:
    if job.status != "finished":
        raise AppError("JOB_NOT_READY", f"Job is {job.status}", 409)
    result = job.result
    return ExportFile(result["content"], result["media_type"], result["filename"])
