"""Đọc file nhập hóa đơn (CSV UTF-8 hoặc XLSX)."""

import csv
from datetime import date, datetime
from decimal import Decimal
import io
import itertools

from openpyxl import load_workbook

from app.domain.errors import AppError
from app.domain.policies.invoice_import import IMPORT_COLUMNS, IMPORT_MAX_ROWS, REQUIRED_COLUMNS


def _cell(value: object) -> object:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float):
        return format(Decimal(str(value)), "f")
    if isinstance(value, int):
        return str(value)
    text = str(value).strip()
    return text or None


def read_import_rows(content: bytes, file_name: str) -> list[tuple[int, dict]]:
    """Return (row number as shown in the file, {column: value}) for every non-empty data row."""
    suffix = file_name.lower().rsplit(".", 1)[-1] if "." in file_name else ""
    if suffix == "csv":
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise AppError("INVALID_ENCODING", "CSV must be UTF-8 encoded", 422) from exc
        raw_rows = list(itertools.islice(csv.reader(io.StringIO(text)), IMPORT_MAX_ROWS + 2))
    elif suffix == "xlsx":
        try:
            workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        except Exception as exc:  # noqa: BLE001 - corrupt or non-XLSX upload
            raise AppError("INVALID_FILE", "File is not a valid XLSX workbook", 422) from exc
        try:
            sheet = workbook.worksheets[0]
            raw_rows = [list(row) for row in itertools.islice(sheet.iter_rows(values_only=True), IMPORT_MAX_ROWS + 2)]
        finally:
            workbook.close()
    else:
        raise AppError("UNSUPPORTED_FILE", "Upload a .csv or .xlsx file", 422)
    if not raw_rows:
        raise AppError("EMPTY_FILE", "File has no header row", 422)
    header = [str(h).strip().lower() if h is not None else "" for h in raw_rows[0]]
    missing = REQUIRED_COLUMNS - set(header)
    if missing:
        raise AppError("MISSING_COLUMNS", f"Missing columns: {', '.join(sorted(missing))}", 422)
    records: list[tuple[int, dict]] = []
    for row_number, raw in enumerate(raw_rows[1:], start=2):
        values = {name: _cell(raw[i]) if i < len(raw) else None for i, name in enumerate(header) if name in IMPORT_COLUMNS}
        if any(v is not None for v in values.values()):
            records.append((row_number, values))
    if len(records) > IMPORT_MAX_ROWS:
        raise AppError("TOO_MANY_ROWS", f"At most {IMPORT_MAX_ROWS} data rows per file", 422)
    if not records:
        raise AppError("EMPTY_FILE", "File has no data rows", 422)
    return records
