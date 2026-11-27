from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal

from app.application.services.sao_ke import LapSaoKe
from app.domain.models.nguoi_dung import UserRow
from app.domain.models.tai_lieu import ExportFile, PdfSection
from app.domain.policies.che_du_lieu import mask_identity
from app.domain.policies.dinh_dang import fmt_date, fmt_datetime, fmt_money
from app.domain.ports.dich_vu_ngoai import BoKetXuat
from app.domain.ports.kho_du_lieu import KhoKhachHang


StatementFormat = Literal["html", "pdf", "csv", "xlsx"]
STATEMENT_HEADERS = ("Ngày", "Mã giao dịch", "Nội dung", "Ghi nợ", "Ghi có", "Số dư")


class XuatSaoKe:
    def __init__(self, sao_ke: LapSaoKe, customers: KhoKhachHang, ket_xuat: BoKetXuat) -> None:
        self.sao_ke = sao_ke
        self.customers = customers
        self.ket_xuat = ket_xuat

    async def thuc_hien(self, user: UserRow, account_id: int, from_date: datetime, to_date: datetime,
                        fmt: StatementFormat) -> ExportFile:
        statement = await self.sao_ke.lap(account_id, user, from_date, to_date)  # ownership + balances
        account = await self.sao_ke.quyen.lay_theo_quyen(account_id, user)
        customer = await self.customers.get(account.customer_id)
        identity = mask_identity(customer.identity_number) if customer else ""
        total_debit = sum((row.debit for row in statement.transactions), Decimal("0"))
        total_credit = sum((row.credit for row in statement.transactions), Decimal("0"))
        generated_at = datetime.now(UTC)
        name = f"sao-ke-{statement.account_number}-{statement.from_date:%Y%m%d}-{statement.to_date:%Y%m%d}"
        rows = [(r.date, r.transaction_code, r.description or "", r.debit or None, r.credit or None, r.balance)
                for r in statement.transactions]

        if fmt == "html":
            return self.ket_xuat.to_html(f"{name}.html", "statement.html", statement=statement, masked_identity=identity,
                                         currency=account.currency, total_debit=total_debit, total_credit=total_credit,
                                         generated_at=generated_at)
        if fmt == "csv":
            return self.ket_xuat.to_csv(f"{name}.csv", STATEMENT_HEADERS, rows)
        if fmt == "xlsx":
            summary = [("Chủ tài khoản", statement.customer_name), ("Số CCCD", identity),
                       ("Số tài khoản", statement.account_number),
                       ("Kỳ sao kê", f"{fmt_date(statement.from_date)} – {fmt_date(statement.to_date)}"),
                       ("Số dư đầu kỳ", statement.opening_balance), ("Tổng ghi nợ", total_debit),
                       ("Tổng ghi có", total_credit), ("Số dư cuối kỳ", statement.closing_balance),
                       ("Xuất lúc", fmt_datetime(generated_at))]
            return self.ket_xuat.to_xlsx(
                f"{name}.xlsx", [("Sao kê", STATEMENT_HEADERS, rows), ("Tổng hợp", ("Mục", "Giá trị"), summary)])
        meta = [("Chủ tài khoản", statement.customer_name), ("Số CCCD", identity),
                ("Số tài khoản", f"{statement.account_number} ({account.currency})"),
                ("Kỳ sao kê", f"{fmt_date(statement.from_date)} – {fmt_date(statement.to_date)}"),
                ("Số dư đầu kỳ", fmt_money(statement.opening_balance))]
        section = PdfSection(
            None, STATEMENT_HEADERS, rows, numeric_columns=frozenset({3, 4, 5}), widths=(1.5, 2.1, 3.4, 1.3, 1.3, 1.4),
            footer=(f"Tổng ({len(rows)} giao dịch)", "", "", total_debit, total_credit, statement.closing_balance),
        )
        return self.ket_xuat.to_pdf(
            f"{name}.pdf", "Sao kê tài khoản", meta, [section], landscape_page=True,
            note=f"Số dư cuối kỳ: {fmt_money(statement.closing_balance)} {account.currency}. "
                 f"Xuất lúc {fmt_datetime(generated_at)} (giờ Việt Nam).")
