from typing import Any

from app.domain.models.cong_viec import CongViec


def mo_ta_cong_viec(job: CongViec, ttl_seconds: int) -> dict[str, Any]:
    result = job.result
    return {
        "job_id": job.id, "kind": job.kind, "format": job.format, "status": job.status,
        "created_at": job.created_at, "started_at": job.started_at, "ended_at": job.ended_at,
        "rows": result.get("rows") if result else None, "filename": result.get("filename") if result else None,
        "download_url": f"/api/v1/jobs/{job.id}?download=true" if result else None,
        "error": "Export failed; see server logs" if job.status == "failed" else None,
        "expires_in_seconds": ttl_seconds,
    }
