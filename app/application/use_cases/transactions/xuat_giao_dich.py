from typing import Any

from app.application.services import xuat_file
from app.application.use_cases.transactions.liet_ke_giao_dich import LietKeGiaoDich
from app.domain.models.tai_lieu import ExportFile
from app.domain.ports.dich_vu_ngoai import BoKetXuat


class XuatGiaoDich:
    def __init__(self, liet_ke: LietKeGiaoDich, ket_xuat: BoKetXuat) -> None:
        self.liet_ke = liet_ke
        self.ket_xuat = ket_xuat

    async def thuc_hien(self, fmt: xuat_file.ListFormat, *, max_rows: int | None = None,
                        **filters: Any) -> tuple[ExportFile, int]:
        """(file, tổng số dòng khớp bộ lọc). ``max_rows`` mặc định là giới hạn xuất đồng bộ."""
        limit = xuat_file.EXPORT_MAX_ROWS if max_rows is None else max_rows
        rows, total = await self.liet_ke.thuc_hien(page=1, page_size=limit + 1, **filters)
        return xuat_file.export_transactions(self.ket_xuat, rows, fmt, max_rows=max_rows), total
