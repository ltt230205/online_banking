"""Downloadable documents: account statement, payment receipt and the admin transaction report.

Figures come from the existing services/repositories (statement, reports); this module only
selects the fields to show and hands them to the renderers in app.common.exporters.
"""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exporters import (
    ExportFile, PdfSection, fmt_date, fmt_datetime, fmt_money, to_csv, to_html, to_pdf, to_xlsx,
)
from app.core.exceptions import AppError, forbidden, not_found
from app.core.masking import mask_identity
from app.repositories.rows import CustomerRow, TransactionRow
from app.repositories.account_repository import AccountRepository
from app.repositories.billing_repository import BillingRepository
from app.repositories.customer_repository import CustomerRepository
from app.repositories.report_repository import ReportRepository
from app.repositories.rows import UserRow
from app.repositories.transaction_repository import TransactionRepository
from app.services.account_service import AccountService
from app.services.report_service import ReportService


StatementFormat = Literal["html", "pdf", "csv", "xlsx"]
ReportFormat = Literal["pdf", "csv", "xlsx"]
ListFormat = Literal["csv", "xlsx"]
EXPORT_MAX_ROWS = 10_000
TYPE_LABELS = {
    "DEPOSIT": "Nộp tiền", "WITHDRAWAL": "Rút tiền", "INTERNAL_TRANSFER": "Chuyển nội bộ",
    "INTERBANK_TRANSFER": "Chuyển liên ngân hàng", "BILL_PAYMENT": "Thanh toán hóa đơn", "FEE": "Phí", "REVERSAL": "Hoàn tiền",
}
STATEMENT_HEADERS = ("Ngày", "Mã giao dịch", "Nội dung", "Ghi nợ", "Ghi có", "Số dư")


class DocumentService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.accounts = AccountService(session)
        self.customers = CustomerRepository(session)

    # ---- statement ------------------------------------------------------------

    async def statement(self, user: UserRow, account_id: int, from_date: datetime, to_date: datetime,
                        fmt: StatementFormat) -> ExportFile:
        statement = await self.accounts.statement(account_id, user, from_date, to_date)  # ownership + balances
        account = await self.accounts.get_authorized(account_id, user)
        customer = await self.customers.get(account.customer_id)
        identity = mask_identity(customer.identity_number) if customer else ""
        total_debit = sum((row.debit for row in statement.transactions), Decimal("0"))
        total_credit = sum((row.credit for row in statement.transactions), Decimal("0"))
        generated_at = datetime.now(UTC)
        name = f"sao-ke-{statement.account_number}-{statement.from_date:%Y%m%d}-{statement.to_date:%Y%m%d}"
        rows = [(r.date, r.transaction_code, r.description or "", r.debit or None, r.credit or None, r.balance)
                for r in statement.transactions]

        if fmt == "html":
            return to_html(f"{name}.html", "statement.html", statement=statement, masked_identity=identity,
                           currency=account.currency, total_debit=total_debit, total_credit=total_credit,
                           generated_at=generated_at)
        if fmt == "csv":
            return to_csv(f"{name}.csv", STATEMENT_HEADERS, rows)
        if fmt == "xlsx":
            summary = [("Chủ tài khoản", statement.customer_name), ("Số CCCD", identity),
                       ("Số tài khoản", statement.account_number),
                       ("Kỳ sao kê", f"{fmt_date(statement.from_date)} – {fmt_date(statement.to_date)}"),
                       ("Số dư đầu kỳ", statement.opening_balance), ("Tổng ghi nợ", total_debit),
                       ("Tổng ghi có", total_credit), ("Số dư cuối kỳ", statement.closing_balance),
                       ("Xuất lúc", fmt_datetime(generated_at))]
            return to_xlsx(f"{name}.xlsx", [("Sao kê", STATEMENT_HEADERS, rows), ("Tổng hợp", ("Mục", "Giá trị"), summary)])
        meta = [("Chủ tài khoản", statement.customer_name), ("Số CCCD", identity),
                ("Số tài khoản", f"{statement.account_number} ({account.currency})"),
                ("Kỳ sao kê", f"{fmt_date(statement.from_date)} – {fmt_date(statement.to_date)}"),
                ("Số dư đầu kỳ", fmt_money(statement.opening_balance))]
        section = PdfSection(
            None, STATEMENT_HEADERS, rows, numeric_columns=frozenset({3, 4, 5}), widths=(1.5, 2.1, 3.4, 1.3, 1.3, 1.4),
            footer=(f"Tổng ({len(rows)} giao dịch)", "", "", total_debit, total_credit, statement.closing_balance),
        )
        return to_pdf(f"{name}.pdf", "Sao kê tài khoản", meta, [section], landscape_page=True,
                      note=f"Số dư cuối kỳ: {fmt_money(statement.closing_balance)} {account.currency}. "
                           f"Xuất lúc {fmt_datetime(generated_at)} (giờ Việt Nam).")

    # ---- receipt ----------------------------------------------------------------

    async def receipt(self, user: UserRow, payment_id: int) -> ExportFile:
        customer = await self.accounts.customer_for_user(user.id)
        billing = BillingRepository(self.session)
        payment = await billing.get_payment(payment_id)
        if payment is None:
            raise not_found("PAYMENT_NOT_FOUND", "Payment not found")
        invoice = await billing.get_invoice(payment.invoice_id)
        account = await AccountRepository(self.session).get(payment.account_id)
        if invoice is None or account is None or account.customer_id != customer.id:
            raise forbidden()
        if payment.status != "SUCCESS":
            raise AppError("PAYMENT_NOT_COMPLETED", "Receipt is available after the payment succeeds", 409)
        transaction = await TransactionRepository(self.session).get(payment.transaction_id)
        meta = [("Mã thanh toán", payment.payment_code),
                ("Mã giao dịch", transaction.transaction_code if transaction else ""),
                ("Thời điểm", fmt_datetime(payment.completed_at)), ("Khách hàng", customer.full_name),
                ("Tài khoản trích nợ", account.account_number), ("Trạng thái", "Thành công")]
        section = PdfSection("Chi tiết hóa đơn", ("Mục", "Giá trị"), [
            ("Mã hóa đơn", invoice.invoice_code), ("Nhà cung cấp", invoice.provider_code),
            ("Dịch vụ", invoice.service_type), ("Mã khách hàng tại nhà cung cấp", invoice.customer_reference),
            ("Kỳ", invoice.billing_period or ""), ("Số tiền", payment.amount), ("Phí", payment.fee),
            ("Tổng trích nợ", payment.amount + payment.fee),
        ], numeric_columns=frozenset({1}), widths=(1.2, 1))
        return to_pdf(f"bien-lai-{payment.payment_code}.pdf", "Biên lai thanh toán hóa đơn", meta, [section],
                      note="Biên lai điện tử được tạo tự động, không cần chữ ký.")

    # ---- admin report -------------------------------------------------------------

    async def admin_report(self, fmt: ReportFormat) -> ExportFile:
        summary = await ReportService(self.session).admin_transactions()
        reports = ReportRepository(self.session)
        breakdown = await reports.admin_breakdown()
        monthly = await reports.admin_monthly(12)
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
            return to_csv(f"{name}.csv", breakdown_headers, breakdown_rows)
        if fmt == "xlsx":
            return to_xlsx(f"{name}.xlsx", [("Tổng quan", ("Chỉ tiêu", "Giá trị"), summary_rows),
                                            ("Theo loại", breakdown_headers, breakdown_rows),
                                            ("Theo tháng", monthly_headers, monthly_rows)])
        return to_pdf(f"{name}.pdf", "Báo cáo giao dịch toàn hệ thống", [("Xuất lúc", fmt_datetime(generated_at))], [
            PdfSection("Tổng quan", ("Chỉ tiêu", "Giá trị"), summary_rows, numeric_columns=frozenset({1}), widths=(2, 1)),
            PdfSection("Theo loại và trạng thái", breakdown_headers, breakdown_rows, numeric_columns=frozenset({2, 3})),
            PdfSection("12 tháng gần nhất (giao dịch thành công)", monthly_headers, monthly_rows,
                       numeric_columns=frozenset({1, 2})),
        ])

    # ---- list exports (rows are already filtered/sorted/masked by the caller) -------------

    @staticmethod
    def ensure_exportable(count: int, max_rows: int | None = None) -> None:
        limit = EXPORT_MAX_ROWS if max_rows is None else max_rows
        if count > limit:
            raise AppError("EXPORT_TOO_LARGE", f"Export is limited to {limit} rows; narrow the filters or use POST /jobs", 422)

    def export_transactions(self, rows: list[TransactionRow], fmt: ListFormat, max_rows: int | None = None) -> ExportFile:
        self.ensure_exportable(len(rows), max_rows)
        headers = ("Thời điểm", "Mã giao dịch", "Loại", "Trạng thái", "Số tiền", "Phí", "Tiền tệ",
                   "TK nguồn (ID)", "TK đích", "Ngân hàng đích", "Nội dung", "Hoàn tất")
        data = [(r.created_at, r.transaction_code, TYPE_LABELS.get(r.transaction_type, r.transaction_type), r.status,
                 r.amount, r.fee, r.currency, r.source_account_id, r.destination_account_number, r.destination_bank_code,
                 r.description or "", r.completed_at) for r in rows]
        name = f"giao-dich-{datetime.now(UTC):%Y%m%d-%H%M}"
        return to_csv(f"{name}.csv", headers, data) if fmt == "csv" else to_xlsx(f"{name}.xlsx", [("Giao dịch", headers, data)])

    def export_customers(self, rows: list[CustomerRow], fmt: ListFormat, max_rows: int | None = None) -> ExportFile:
        """Rows must already be masked (CustomerService.list_for_staff)."""
        self.ensure_exportable(len(rows), max_rows)
        headers = ("Mã KH", "Họ tên", "Ngày sinh", "CCCD (che)", "Điện thoại (che)", "Địa chỉ", "KYC", "Duyệt KYC lúc")
        data = [(r.customer_code, r.full_name, r.date_of_birth, r.identity_number, r.phone, r.address or "",
                 r.kyc_status, r.kyc_verified_at) for r in rows]
        name = f"khach-hang-{datetime.now(UTC):%Y%m%d-%H%M}"
        return to_csv(f"{name}.csv", headers, data) if fmt == "csv" else to_xlsx(f"{name}.xlsx", [("Khách hàng", headers, data)])
