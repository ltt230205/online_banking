from datetime import UTC, datetime

from app.application.services.report_cache import invalidate_reports
from app.application.services.current_customer import HoSoKhachHang
from app.application.services.audit_log import GhiNhatKy
from app.application.services.otp import DichVuOtp
from app.application.services.notification import GuiThongBao
from app.domain.errors import AppError, forbidden, not_found
from app.domain.models.invoice import PaymentRow
from app.domain.models.user import UserRow
from app.domain.policies.formatting import format_vnd
from app.domain.policies.invoice import yeu_cau_hoa_don_thanh_toan_duoc
from app.domain.ports.common import PhienGiaoDich
from app.domain.ports.external_services import BoNhoDem
from app.domain.ports.repositories import KhoGiaoDich, KhoHoaDon, KhoTaiKhoan


class XacNhanThanhToan:
    def __init__(self, phien: PhienGiaoDich, ho_so: HoSoKhachHang, accounts: KhoTaiKhoan, billing: KhoHoaDon,
                 transactions: KhoGiaoDich, otp: DichVuOtp, nhat_ky: GhiNhatKy, thong_bao: GuiThongBao,
                 cache: BoNhoDem) -> None:
        self.phien = phien
        self.ho_so = ho_so
        self.accounts = accounts
        self.billing = billing
        self.transactions = transactions
        self.otp = otp
        self.nhat_ky = nhat_ky
        self.thong_bao = thong_bao
        self.cache = cache

    async def thuc_hien(self, user: UserRow, payment_id: int, otp_code: str) -> PaymentRow:
        customer = await self.ho_so.lay_da_xac_minh(user.id)
        payment = await self.billing.get_payment(payment_id, lock=True)
        if payment is None:
            raise not_found("PAYMENT_NOT_FOUND", "Payment not found")
        account = await self.accounts.get(payment.account_id)
        invoice = await self.billing.get_invoice(payment.invoice_id)
        if account is None or invoice is None or account.customer_id != customer.id or invoice.customer_id != customer.id:
            raise forbidden()
        if payment.status in {"SUCCESS", "FAILED", "CANCELLED"}:
            raise AppError("PAYMENT_ALREADY_COMPLETED", "Payment is already completed", 409)
        await self.otp.verify(user_id=user.id, purpose="BILL_PAYMENT", code=otp_code, payment_id=payment.id)
        locked_account = (await self.accounts.lock_accounts([account.id])).get(account.id)
        locked_invoice = await self.billing.get_invoice(invoice.id, lock=True)
        if locked_account is None or locked_account.status != "ACTIVE":
            raise AppError("ACCOUNT_LOCKED", "Account is not active", 409)
        # Hóa đơn biến mất giữa chừng được báo như đã thanh toán.
        yeu_cau_hoa_don_thanh_toan_duoc(locked_invoice.status if locked_invoice else "PAID")
        debit = payment.amount + payment.fee
        if locked_account.balance < debit:
            raise AppError("INSUFFICIENT_BALANCE", "Account balance is insufficient", 409)
        before = locked_account.balance
        if not await self.accounts.set_balance(locked_account, before - debit):
            raise AppError("VERSION_CONFLICT", "Account was modified concurrently", 409)
        await self.accounts.add_entry(payment.transaction_id, locked_account.id, "DEBIT", debit, before, before - debit)
        now = datetime.now(UTC)
        await self.transactions.set_status(payment.transaction_id, "SUCCESS", completed_at=now)
        completed = await self.billing.complete_payment(payment.id, now)
        if not await self.billing.mark_invoice_paid(locked_invoice, now):
            raise AppError("VERSION_CONFLICT", "Invoice was modified concurrently", 409)
        await self.nhat_ky.ghi(user_id=user.id, action="PAYMENT_SUCCESS", resource_type="payments", resource_id=payment.id)
        await self.thong_bao.create_in_app(
            user.id, "PAYMENT_SUCCESS", "Thanh toán thành công", f"Hóa đơn {locked_invoice.invoice_code} đã được thanh toán.",
        )
        await self.phien.commit()
        await invalidate_reports(self.cache, locked_account.customer_id)
        await self.thong_bao.send_email(
            user_id=user.id, email=user.email, subject="Thanh toán hóa đơn thành công", event_type="PAYMENT_SUCCESS",
            body=(
                f"Hóa đơn {locked_invoice.invoice_code} ({locked_invoice.provider_code}"
                f"{', kỳ ' + locked_invoice.billing_period if locked_invoice.billing_period else ''}) đã được thanh toán.\n"
                f"Số tiền: {format_vnd(debit)} {locked_invoice.currency}\n"
                f"Mã thanh toán: #{completed.id}"
            ),
        )
        return completed
