from app.application.services import file_export
from app.application.use_cases.customers.list_customers import LietKeKhachHang
from app.domain.models.document import ExportFile
from app.domain.ports.external_services import BoKetXuat


class XuatKhachHang:
    def __init__(self, liet_ke: LietKeKhachHang, ket_xuat: BoKetXuat) -> None:
        self.liet_ke = liet_ke
        self.ket_xuat = ket_xuat

    async def thuc_hien(self, fmt: file_export.ListFormat, *, kyc_status: str | None, q: str | None, sort: str | None,
                        max_rows: int | None = None) -> tuple[ExportFile, int]:
        """(file, tổng số dòng khớp bộ lọc). ``max_rows`` mặc định là giới hạn xuất đồng bộ."""
        limit = file_export.EXPORT_MAX_ROWS if max_rows is None else max_rows
        rows, total = await self.liet_ke.thuc_hien(page=1, page_size=limit + 1, kyc_status=kyc_status, q=q, sort=sort)
        return file_export.export_customers(self.ket_xuat, rows, fmt, max_rows=max_rows), total
