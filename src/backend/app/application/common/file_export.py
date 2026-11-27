"""File tải về dạng danh sách và giới hạn số dòng."""

from datetime import UTC, datetime
from typing import Literal

from app.domain.errors import AppError
from app.domain.models.transaction import TransactionRow
from app.domain.models.customer import CustomerRow
from app.domain.models.document import ExportFile
from app.domain.ports.external_services import BoKetXuat


ListFormat = Literal["csv", "xlsx"]
EXPORT_MAX_ROWS = 10_000
TYPE_LABELS = {
    "DEPOSIT": "Nộp tiền", "WITHDRAWAL": "Rút tiền", "INTERNAL_TRANSFER": "Chuyển nội bộ",
    "INTERBANK_TRANSFER": "Chuyển liên ngân hàng", "BILL_PAYMENT": "Thanh toán hóa đơn", "FEE": "Phí", "REVERSAL": "Hoàn tiền",
}


def ensure_exportable(count: int, max_rows: int | None = None) -> None:
    limit = EXPORT_MAX_ROWS if max_rows is None else max_rows
    if count > limit:
        raise AppError("EXPORT_TOO_LARGE", f"Export is limited to {limit} rows; narrow the filters or use POST /jobs", 422)


def export_transactions(ket_xuat: BoKetXuat, rows: list[TransactionRow], fmt: ListFormat,
                        max_rows: int | None = None) -> ExportFile:
    ensure_exportable(len(rows), max_rows)
    headers = ("Thời điểm", "Mã giao dịch", "Loại", "Trạng thái", "Số tiền", "Phí", "Tiền tệ",
               "TK nguồn (ID)", "TK đích", "Ngân hàng đích", "Nội dung", "Hoàn tất")
    data = [(r.created_at, r.transaction_code, TYPE_LABELS.get(r.transaction_type, r.transaction_type), r.status,
             r.amount, r.fee, r.currency, r.source_account_id, r.destination_account_number, r.destination_bank_code,
             r.description or "", r.completed_at) for r in rows]
    name = f"giao-dich-{datetime.now(UTC):%Y%m%d-%H%M}"
    if fmt == "csv":
        return ket_xuat.to_csv(f"{name}.csv", headers, data)
    return ket_xuat.to_xlsx(f"{name}.xlsx", [("Giao dịch", headers, data)])


def export_customers(ket_xuat: BoKetXuat, rows: list[CustomerRow], fmt: ListFormat,
                     max_rows: int | None = None) -> ExportFile:
    """Rows must already be masked (LietKeKhachHang)."""
    ensure_exportable(len(rows), max_rows)
    headers = ("Mã KH", "Họ tên", "Ngày sinh", "CCCD (che)", "Điện thoại (che)", "Địa chỉ", "KYC", "Duyệt KYC lúc")
    data = [(r.customer_code, r.full_name, r.date_of_birth, r.identity_number, r.phone, r.address or "",
             r.kyc_status, r.kyc_verified_at) for r in rows]
    name = f"khach-hang-{datetime.now(UTC):%Y%m%d-%H%M}"
    if fmt == "csv":
        return ket_xuat.to_csv(f"{name}.csv", headers, data)
    return ket_xuat.to_xlsx(f"{name}.xlsx", [("Khách hàng", headers, data)])
