from app.application.services import xuat_file
from app.application.use_cases.customers.liet_ke_khach_hang import LietKeKhachHang
from app.domain.models.tai_lieu import ExportFile
from app.domain.ports.dich_vu_ngoai import BoKetXuat


class XuatKhachHang:
    def __init__(self, liet_ke: LietKeKhachHang, ket_xuat: BoKetXuat) -> None:
        self.liet_ke = liet_ke
        self.ket_xuat = ket_xuat

    async def thuc_hien(self, fmt: xuat_file.ListFormat, *, kyc_status: str | None, q: str | None, sort: str | None,
                        max_rows: int | None = None) -> tuple[ExportFile, int]:
        """(file, tổng số dòng khớp bộ lọc). ``max_rows`` mặc định là giới hạn xuất đồng bộ."""
        limit = xuat_file.EXPORT_MAX_ROWS if max_rows is None else max_rows
        rows, total = await self.liet_ke.thuc_hien(page=1, page_size=limit + 1, kyc_status=kyc_status, q=q, sort=sort)
        return xuat_file.export_customers(self.ket_xuat, rows, fmt, max_rows=max_rows), total
