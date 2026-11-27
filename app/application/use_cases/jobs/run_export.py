"""Phần nghiệp vụ chạy trong worker: kiểm tra lại người tạo rồi dùng lại các use case xuất file."""

from datetime import UTC, datetime

from app.application.use_cases.customers.export_customers import XuatKhachHang
from app.application.use_cases.reports.export_transaction_report import XuatBaoCaoGiaoDich
from app.application.use_cases.transactions.export_transactions import XuatGiaoDich
from app.domain.policies.job import JOB_MAX_ROWS, KIND_RULES
from app.domain.ports.repositories import KhoNguoiDung


class ChayXuatFile:
    def __init__(self, users: KhoNguoiDung, giao_dich: XuatGiaoDich, khach_hang: XuatKhachHang,
                 bao_cao: XuatBaoCaoGiaoDich) -> None:
        self.users = users
        self.giao_dich = giao_dich
        self.khach_hang = khach_hang
        self.bao_cao = bao_cao

    async def thuc_hien(self, kind: str, fmt: str, filters: dict, user_id: int) -> dict:
        user = await self.users.get(user_id)
        if user is None or user.status != "ACTIVE" or user.role_name not in KIND_RULES[kind][0]:
            raise PermissionError("Job owner is no longer allowed to run this export")
        rows_count = None
        if kind == "transactions_export":
            document, rows_count = await self.giao_dich.thuc_hien(
                fmt, max_rows=JOB_MAX_ROWS, user=user, transaction_type=filters.get("type"),
                status=filters.get("status"), from_date=_date(filters.get("from_date")),
                to_date=_date(filters.get("to_date")), q=filters.get("q"), sort=filters.get("sort"),
            )
        elif kind == "customers_export":
            document, rows_count = await self.khach_hang.thuc_hien(
                fmt, max_rows=JOB_MAX_ROWS, kyc_status=filters.get("kyc_status"),
                q=filters.get("q"), sort=filters.get("sort"),
            )
        else:
            document = await self.bao_cao.thuc_hien(fmt)
        return {"filename": document.filename, "media_type": document.media_type, "content": document.content,
                "rows": rows_count, "finished_at": datetime.now(UTC).isoformat()}


def _date(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None
