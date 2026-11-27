import secrets

from app.application.services.current_customer import HoSoKhachHang
from app.application.services.audit_log import GhiNhatKy
from app.application.services.otp import DichVuOtp
from app.application.services.notification import GuiThongBao
from app.domain.errors import AppError, not_found
from app.domain.models.invoice import PaymentRow
from app.domain.models.user import UserRow
from app.domain.policies.formatting import format_vnd
from app.domain.policies.invoice import yeu_cau_hoa_don_thanh_toan_duoc
from app.domain.ports.common import PhienGiaoDich
from app.domain.ports.repositories import KhoGiaoDich, KhoHoaDon, KhoTaiKhoan


class TaoThanhToan:
    def __init__(self, phien: PhienGiaoDich, ho_so: HoSoKhachHang, accounts: KhoTaiKhoan, billing: KhoHoaDon,
                 transactions: KhoGiaoDich, otp: DichVuOtp, nhat_ky: GhiNhatKy, thong_bao: GuiThongBao) -> None:
        self.phien = phien
        self.ho_so = ho_so
        self.accounts = accounts
        self.billing = billing
        self.transactions = transactions
        self.otp = otp
        self.nhat_ky = nhat_ky
        self.thong_bao = thong_bao

    async def thuc_hien(self, user: UserRow, invoice_id: int, account_id: int) -> tuple[PaymentRow, str]:
        customer = await self.ho_so.lay_da_xac_minh(user.id)
        invoice = await self.billing.get_invoice(invoice_id)
        if invoice is None or invoice.customer_id != customer.id:
            raise not_found("INVOICE_NOT_FOUND", "Invoice not found")
        yeu_cau_hoa_don_thanh_toan_duoc(invoice.status)
        account = await self.accounts.get(account_id)
        if account is None or account.customer_id != customer.id:
            raise not_found("ACCOUNT_NOT_FOUND", "Account not found")
        if account.status != "ACTIVE":
            raise AppError("ACCOUNT_LOCKED", "Account is not active", 409)
        if account.balance < invoice.amount:
            raise AppError("INSUFFICIENT_BALANCE", "Account balance is insufficient", 409)
        transaction = await self.transactions.create(
            code=f"TXN-{secrets.token_hex(8).upper()}", kind="BILL_PAYMENT", source_id=account.id,
            destination_id=None, destination_number=None, bank_code=None, destination_name=None,
            amount=invoice.amount, currency=invoice.currency, description=f"Thanh toán hóa đơn {invoice.invoice_code}",
            initiated_by=user.id,
        )
        payment = await self.billing.create_payment(
            invoice.id, account.id, transaction.id, invoice.amount, f"PAY-{secrets.token_hex(8).upper()}",
        )
        code = await self.otp.create(user_id=user.id, purpose="BILL_PAYMENT", payment_id=payment.id)
        await self.nhat_ky.ghi(user_id=user.id, action="PAYMENT_CREATED", resource_type="payments", resource_id=payment.id)
        await self.phien.commit()
        await self.thong_bao.send_otp(
            user_id=user.id, email=user.email, phone=customer.phone, purpose="BILL_PAYMENT", code=code,
            reference=f"hóa đơn {invoice.invoice_code} ({format_vnd(invoice.amount)} {invoice.currency})",
        )
        return payment, code
