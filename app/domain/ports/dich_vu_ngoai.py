"""Các hệ thống ngoài CSDL: gửi tin, hàng đợi, cache, cổng liên ngân hàng, xuất và đọc file."""

from collections.abc import Awaitable, Callable, Iterable, Sequence
from decimal import Decimal
from typing import Any, Protocol, TypeVar

from app.domain.models.cong_viec import CongViec
from app.domain.models.tai_lieu import ExportFile, PdfSection
from app.domain.models.tin_nhan import OutboundMessage


T = TypeVar("T")


class MessageSender(Protocol):
    channel: str

    async def send(self, message: OutboundMessage) -> None: ...


class HangDoiEmail(Protocol):
    async def xep_hang(self, message: OutboundMessage) -> bool:
        """False: không xếp được, người gọi phải gửi trực tiếp."""


class HangDoiXuatFile(Protocol):
    async def tao(self, kind: str, fmt: str, filters: dict, user_id: int) -> CongViec | None:
        """None khi không có worker nào đang chạy."""

    async def lay(self, job_id: str) -> CongViec | None: ...


class BoNhoDem(Protocol):
    def key(self, *parts: object) -> str: ...

    async def delete(self, *keys: str) -> None: ...

    async def remember_row(self, key: str, ttl: int, row_type: type[T], loader: Callable[[], Awaitable[T]]) -> T: ...

    async def remember_rows(self, key: str, ttl: int, row_type: type[T],
                            loader: Callable[[], Awaitable[list[T]]]) -> list[T]: ...

    async def remember_json(self, key: str, ttl: int, loader: Callable[[], Awaitable[dict]]) -> dict: ...


class CongLienNganHang(Protocol):
    def transfer(self, *, transaction_code: str, account_number: str, bank_code: str,
                 amount: Decimal) -> dict[str, object]: ...


class BoKetXuat(Protocol):
    def to_csv(self, filename: str, headers: Sequence[str], rows: Iterable[Sequence[Any]]) -> ExportFile: ...

    def to_xlsx(self, filename: str,
                sheets: Sequence[tuple[str, Sequence[str], Iterable[Sequence[Any]]]]) -> ExportFile: ...

    def to_html(self, filename: str, template: str, **context: Any) -> ExportFile: ...

    def to_pdf(self, filename: str, title: str, meta: Sequence[tuple[str, str]], sections: Sequence[PdfSection],
               *, landscape_page: bool = False, note: str | None = None) -> ExportFile: ...


# (nội dung, tên file) -> [(số dòng trong file, {cột: giá trị})]
DocFileNhap = Callable[[bytes, str], list[tuple[int, dict]]]
