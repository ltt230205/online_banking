from app.application.services.khach_hang_hien_tai import HoSoKhachHang
from app.domain.loi import AppError, forbidden, not_found
from app.domain.models.nguoi_dung import UserRow
from app.domain.models.tai_lieu import ExportFile, PdfSection
from app.domain.policies.dinh_dang import fmt_datetime
from app.domain.ports.dich_vu_ngoai import BoKetXuat
from app.domain.ports.kho_du_lieu import KhoGiaoDich, KhoHoaDon, KhoTaiKhoan


class XuatBienLai:
    def __init__(self, ho_so: HoSoKhachHang, billing: KhoHoaDon, accounts: KhoTaiKhoan, transactions: KhoGiaoDich,
                 ket_xuat: BoKetXuat) -> None:
        self.ho_so = ho_so
        self.billing = billing
        self.accounts = accounts
        self.transactions = transactions
        self.ket_xuat = ket_xuat

    async def thuc_hien(self, user: UserRow, payment_id: int) -> ExportFile:
        customer = await self.ho_so.lay(user.id)
        payment = await self.billing.get_payment(payment_id)
        if payment is None:
            raise not_found("PAYMENT_NOT_FOUND", "Payment not found")
        invoice = await self.billing.get_invoice(payment.invoice_id)
        account = await self.accounts.get(payment.account_id)
        if invoice is None or account is None or account.customer_id != customer.id:
            raise forbidden()
        if payment.status != "SUCCESS":
            raise AppError("PAYMENT_NOT_COMPLETED", "Receipt is available after the payment succeeds", 409)
        transaction = await self.transactions.get(payment.transaction_id)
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
        return self.ket_xuat.to_pdf(f"bien-lai-{payment.payment_code}.pdf", "Biên lai thanh toán hóa đơn", meta, [section],
                                    note="Biên lai điện tử được tạo tự động, không cần chữ ký.")
