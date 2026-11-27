"""File renderers shared by exports: CSV (UTF-8 BOM), XLSX (openpyxl), PDF (ReportLab) and HTML (Jinja2).

Renderers only format values that services already computed; no business logic lives here.
PDF uses the bundled DejaVu Sans font (Bitstream Vera licence, see app/static/fonts/DejaVu-LICENSE.txt)
so Vietnamese diacritics render correctly on any machine.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import io
from pathlib import Path
from typing import Any, Iterable, Sequence
from urllib.parse import quote

from fastapi import Response
from jinja2 import Environment, FileSystemLoader, select_autoescape
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


APP_DIR = Path(__file__).resolve().parents[1]
FONT_DIR = APP_DIR / "static" / "fonts"
BANK_NAME = "Online Banking"
VN_TZ = timezone(timedelta(hours=7), "ICT")  # Vietnam has no daylight saving time

templates = Environment(
    loader=FileSystemLoader(APP_DIR / "templates"),
    autoescape=select_autoescape(["html", "xml"], default_for_string=True, default=True),
)

_fonts_registered = False


def _register_fonts() -> None:
    global _fonts_registered
    if not _fonts_registered:
        pdfmetrics.registerFont(TTFont("DejaVuSans", str(FONT_DIR / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))
        pdfmetrics.registerFontFamily("DejaVuSans", normal="DejaVuSans", bold="DejaVuSans-Bold")
        _fonts_registered = True


def local_time(value: datetime) -> datetime:
    return value.astimezone(VN_TZ)


def fmt_datetime(value: datetime | None) -> str:
    return local_time(value).strftime("%d/%m/%Y %H:%M") if value else ""


def fmt_date(value: date | datetime | None) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        value = local_time(value)
    return value.strftime("%d/%m/%Y")


def fmt_money(value: Decimal | int | None) -> str:
    if value is None:
        return ""
    return f"{Decimal(value):,.0f}".replace(",", ".")


templates.filters.update(money=fmt_money, datetime_vn=fmt_datetime, date_vn=fmt_date)


@dataclass(frozen=True)
class ExportFile:
    content: bytes
    media_type: str
    filename: str
    inline: bool = False

    def response(self) -> Response:
        disposition = "inline" if self.inline else "attachment"
        ascii_name = self.filename.encode("ascii", "ignore").decode() or "export"
        return Response(
            content=self.content, media_type=self.media_type,
            headers={"Content-Disposition": f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(self.filename)}"},
        )


def _cell(value: Any) -> Any:
    if isinstance(value, datetime):
        return fmt_datetime(value)
    if isinstance(value, date):
        return fmt_date(value)
    return "" if value is None else value


def to_csv(filename: str, headers: Sequence[str], rows: Iterable[Sequence[Any]]) -> ExportFile:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([str(v) if isinstance(v, Decimal) else _cell(v) for v in row])
    # BOM so Excel opens UTF-8 Vietnamese text correctly.
    return ExportFile(("﻿" + buffer.getvalue()).encode("utf-8"), "text/csv; charset=utf-8", filename)


def to_xlsx(filename: str, sheets: Sequence[tuple[str, Sequence[str], Iterable[Sequence[Any]]]]) -> ExportFile:
    workbook = Workbook()
    workbook.remove(workbook.active)
    for title, headers, rows in sheets:
        sheet = workbook.create_sheet(title[:31])
        sheet.append(list(headers))
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1F4E79")
            cell.alignment = Alignment(vertical="center")
        widths = [len(str(h)) for h in headers]
        for row in rows:
            values = [float(v) if isinstance(v, Decimal) else _cell(v) for v in row]
            sheet.append(values)
            widths = [max(w, len(str(v))) for w, v in zip(widths, values)]
        for row_cells in sheet.iter_rows(min_row=2):
            for cell in row_cells:
                if isinstance(cell.value, float):
                    cell.number_format = "#,##0"
        for index, width in enumerate(widths, start=1):
            sheet.column_dimensions[get_column_letter(index)].width = min(max(width + 2, 10), 60)
        sheet.freeze_panes = "A2"
    buffer = io.BytesIO()
    workbook.save(buffer)
    return ExportFile(buffer.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", filename)


def to_html(filename: str, template: str, **context: Any) -> ExportFile:
    html = templates.get_template(template).render(bank_name=BANK_NAME, **context)
    return ExportFile(html.encode("utf-8"), "text/html; charset=utf-8", filename, inline=True)


@dataclass(frozen=True)
class PdfSection:
    title: str | None
    headers: Sequence[str]
    rows: Sequence[Sequence[Any]]
    numeric_columns: frozenset[int] = frozenset()
    footer: Sequence[Any] | None = None
    widths: Sequence[float] | None = None  # relative column widths


def to_pdf(filename: str, title: str, meta: Sequence[tuple[str, str]], sections: Sequence[PdfSection],
           *, landscape_page: bool = False, note: str | None = None) -> ExportFile:
    _register_fonts()
    styles = {
        "title": ParagraphStyle("title", fontName="DejaVuSans-Bold", fontSize=15, leading=19, spaceAfter=4),
        "bank": ParagraphStyle("bank", fontName="DejaVuSans-Bold", fontSize=10, textColor=colors.HexColor("#1F4E79")),
        "meta": ParagraphStyle("meta", fontName="DejaVuSans", fontSize=9, leading=12),
        "h2": ParagraphStyle("h2", fontName="DejaVuSans-Bold", fontSize=11, spaceBefore=8, spaceAfter=4),
        "cell": ParagraphStyle("cell", fontName="DejaVuSans", fontSize=8, leading=10),
        "num": ParagraphStyle("num", fontName="DejaVuSans", fontSize=8, leading=10, alignment=TA_RIGHT),
        "head": ParagraphStyle("head", fontName="DejaVuSans-Bold", fontSize=8, leading=10, textColor=colors.white),
        "note": ParagraphStyle("note", fontName="DejaVuSans", fontSize=7.5, textColor=colors.grey, spaceBefore=8),
    }

    def text(value: Any, style: str = "cell") -> Paragraph:
        if isinstance(value, Decimal):
            value, style = fmt_money(value), "num"
        # Paragraph parses a small markup language; escape so data cannot inject tags.
        raw = str(_cell(value))
        return Paragraph(raw.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"), styles[style])

    pagesize = landscape(A4) if landscape_page else A4
    buffer = io.BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=pagesize, leftMargin=14 * mm, rightMargin=14 * mm,
                                 topMargin=14 * mm, bottomMargin=14 * mm, title=title, author=BANK_NAME)
    story: list[Any] = [text(BANK_NAME, "bank"), text(title, "title")]
    story += [text(f"{label}: {value}", "meta") for label, value in meta]
    width = pagesize[0] - 28 * mm
    for section in sections:
        if section.title:
            story.append(text(section.title, "h2"))
        else:
            story.append(Spacer(1, 6))
        data = [[text(h, "head") for h in section.headers]]
        data += [[text(v, "num" if i in section.numeric_columns else "cell") for i, v in enumerate(row)] for row in section.rows]
        if section.footer:
            data.append([text(v, "num" if i in section.numeric_columns else "cell") for i, v in enumerate(section.footer)])
        ratios = section.widths or [1] * len(section.headers)
        table = Table(data, colWidths=[width * r / sum(ratios) for r in ratios], repeatRows=1)
        style = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E79")),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#B7C4D1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F6FA")]),
        ]
        if section.footer:
            style.append(("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#DDE6EF")))
        table.setStyle(TableStyle(style))
        story.append(table)
    if note:
        story.append(text(note, "note"))
    document.build(story)
    return ExportFile(buffer.getvalue(), "application/pdf", filename)
