from datetime import UTC, datetime
from typing import Literal

from app.application.services.transaction_statistics import ThongKeGiaoDich
from app.application.services.file_export import TYPE_LABELS
from app.domain.models.document import ExportFile, PdfSection
from app.domain.policies.formatting import fmt_datetime
from app.domain.ports.external_services import BoKetXuat
from app.domain.ports.repositories import KhoBaoCao


ReportFormat = Literal["pdf", "csv", "xlsx"]


class XuatBaoCaoGiaoDich:
    def __init__(self, thong_ke: ThongKeGiaoDich, reports: KhoBaoCao, ket_xuat: BoKetXuat) -> None:
        self.thong_ke = thong_ke
        self.reports = reports
        self.ket_xuat = ket_xuat

    async def thuc_hien(self, fmt: ReportFormat) -> ExportFile:
        summary = await self.thong_ke.lay()
        breakdown = await self.reports.admin_breakdown()
        monthly = await self.reports.admin_monthly(12)
        generated_at = datetime.now(UTC)
        name = f"bao-cao-giao-dich-{generated_at:%Y%m%d-%H%M}"
        summary_rows = [("Tổng số giao dịch", summary.total_transactions),
                        ("Thành công", summary.successful_transactions), ("Thất bại", summary.failed_transactions),
                        ("Tổng tiền chuyển khoản thành công", summary.total_transfer_amount)]
        breakdown_headers = ("Loại giao dịch", "Trạng thái", "Số giao dịch", "Tổng tiền")
        breakdown_rows = [(TYPE_LABELS.get(r.transaction_type, r.transaction_type), r.status, r.transaction_count, r.total_amount)
                          for r in breakdown]
        monthly_headers = ("Tháng", "Số giao dịch thành công", "Tổng tiền")
        monthly_rows = [(r.month, r.transaction_count, r.total_amount) for r in monthly]
        if fmt == "csv":
            return self.ket_xuat.to_csv(f"{name}.csv", breakdown_headers, breakdown_rows)
        if fmt == "xlsx":
            return self.ket_xuat.to_xlsx(f"{name}.xlsx", [("Tổng quan", ("Chỉ tiêu", "Giá trị"), summary_rows),
                                                          ("Theo loại", breakdown_headers, breakdown_rows),
                                                          ("Theo tháng", monthly_headers, monthly_rows)])
        return self.ket_xuat.to_pdf(
            f"{name}.pdf", "Báo cáo giao dịch toàn hệ thống", [("Xuất lúc", fmt_datetime(generated_at))], [
                PdfSection("Tổng quan", ("Chỉ tiêu", "Giá trị"), summary_rows, numeric_columns=frozenset({1}), widths=(2, 1)),
                PdfSection("Theo loại và trạng thái", breakdown_headers, breakdown_rows, numeric_columns=frozenset({2, 3})),
                PdfSection("12 tháng gần nhất (giao dịch thành công)", monthly_headers, monthly_rows,
                           numeric_columns=frozenset({1, 2})),
            ])
