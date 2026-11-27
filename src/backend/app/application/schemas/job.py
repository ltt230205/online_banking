from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class JobFilters(BaseModel):
    """Same filters as the synchronous list endpoints."""

    q: str | None = Field(default=None, max_length=100)
    sort: str | None = Field(default=None, max_length=40)
    type: str | None = Field(default=None, max_length=30)
    status: str | None = Field(default=None, max_length=20)
    kyc_status: str | None = Field(default=None, max_length=20)
    from_date: datetime | None = None
    to_date: datetime | None = None


class JobCreateRequest(BaseModel):
    kind: Literal["transactions_export", "customers_export", "admin_report"]
    format: Literal["csv", "xlsx", "pdf"]
    filters: JobFilters = JobFilters()


class JobResponse(BaseModel):
    job_id: str
    kind: str | None
    format: str | None
    status: str
    created_at: datetime | None
    started_at: datetime | None
    ended_at: datetime | None
    rows: int | None
    filename: str | None
    download_url: str | None
    error: str | None
    expires_in_seconds: int
