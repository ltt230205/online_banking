from datetime import UTC, datetime

from app.application.services.report_cache import invalidate_reports
from app.application.services.current_customer import HoSoKhachHang
from app.application.services.audit_log import GhiNhatKy
from app.application.services.otp import DichVuOtp
from app.application.services.notification import GuiThongBao
from app.domain.errors import AppError, forbidden, not_found
from app.domain.models.transaction import TransactionRow
from app.domain.models.user import UserRow
from app.domain.policies.formatting import format_vnd
from app.domain.ports.common import PhienGiaoDich
from app.domain.ports.external_services import BoNhoDem, CongLienNganHang
from app.domain.ports.repositories import KhoGiaoDich, KhoTaiKhoan


class XacNhanChuyenTien:
    def __init__(self, phien: PhienGiaoDich, ho_so: HoSoKhachHang, accounts: KhoTaiKhoan, transactions: KhoGiaoDich,
                 otp: DichVuOtp, nhat_ky: GhiNhatKy, thong_bao: GuiThongBao, cong: CongLienNganHang,
                 cache: BoNhoDem) -> None:
        self.phien = phien
        self.ho_so = ho_so
        self.accounts = accounts
        self.transactions = transactions
        self.otp = otp
        self.nhat_ky = nhat_ky
        self.thong_bao = thong_bao
        self.cong = cong
        self.cache = cache

    async def thuc_hien(self, user: UserRow, transaction_id: int, otp_code: str) -> TransactionRow:
        customer = await self.ho_so.lay_da_xac_minh(user.id)
        transaction = await self.transactions.get(transaction_id, lock=True)
        if transaction is None:
            raise not_found("TRANSACTION_NOT_FOUND", "Transaction not found")
        source = await self.accounts.get(transaction.source_account_id) if transaction.source_account_id else None
        if source is None or source.customer_id != customer.id:
            raise forbidden()
        if transaction.status in {"SUCCESS", "FAILED", "CANCELLED"}:
            raise AppError("TRANSACTION_ALREADY_COMPLETED", "Transaction is already completed", 409)
        await self.otp.verify(user_id=user.id, purpose="TRANSFER", code=otp_code, transaction_id=transaction.id)
        account_ids = [source.id]
        if transaction.destination_account_id:
            account_ids.append(transaction.destination_account_id)
        locked = await self.accounts.lock_accounts(account_ids)
        source = locked.get(source.id)
        destination = locked.get(transaction.destination_account_id) if transaction.destination_account_id else None
        if source is None or source.status != "ACTIVE":
            raise AppError("ACCOUNT_LOCKED", "Source account is not active", 409)
        debit_amount = transaction.amount + transaction.fee
        if source.balance < debit_amount:
            raise AppError("INSUFFICIENT_BALANCE", "Account balance is insufficient", 409)
        if transaction.transaction_type == "INTERBANK_TRANSFER":
            result = self.cong.transfer(
                transaction_code=transaction.transaction_code, account_number=transaction.destination_account_number or "",
                bank_code=transaction.destination_bank_code or "", amount=transaction.amount,
            )
            if not result["success"]:
                failed = await self.transactions.set_status(transaction.id, "FAILED", failure_reason="External bank rejected the transfer")
                await self.nhat_ky.ghi(user_id=user.id, action="TRANSFER_FAILED", resource_type="transactions", resource_id=transaction.id)
                await self.phien.commit()
                return failed
        elif destination is None or destination.status != "ACTIVE":
            raise AppError("DESTINATION_ACCOUNT_INVALID", "Destination account is not active", 409)
        source_before = source.balance
        if not await self.accounts.set_balance(source, source.balance - debit_amount):
            raise AppError("VERSION_CONFLICT", "Source account was modified concurrently", 409)
        await self.accounts.add_entry(transaction.id, source.id, "DEBIT", debit_amount, source_before, source_before - debit_amount)
        if destination:
            destination_before = destination.balance
            if not await self.accounts.set_balance(destination, destination.balance + transaction.amount):
                raise AppError("VERSION_CONFLICT", "Destination account was modified concurrently", 409)
            await self.accounts.add_entry(
                transaction.id, destination.id, "CREDIT", transaction.amount,
                destination_before, destination_before + transaction.amount,
            )
        completed = await self.transactions.set_status(transaction.id, "SUCCESS", completed_at=datetime.now(UTC))
        await self.nhat_ky.ghi(user_id=user.id, action="TRANSFER_SUCCESS", resource_type="transactions", resource_id=transaction.id)
        await self.thong_bao.create_in_app(
            user.id, "TRANSFER_SUCCESS", "Chuyển khoản thành công", f"Giao dịch {transaction.transaction_code} đã thành công.",
        )
        await self.phien.commit()
        await invalidate_reports(self.cache, source.customer_id, destination.customer_id if destination else None)
        await self.thong_bao.send_email(
            user_id=user.id, email=user.email, subject="Chuyển khoản thành công", event_type="TRANSFER_SUCCESS",
            body=(
                f"Giao dịch {transaction.transaction_code} đã thành công.\n"
                f"Số tiền: {format_vnd(transaction.amount)} {transaction.currency}\n"
                f"Tài khoản nhận: {transaction.destination_account_number} ({transaction.destination_bank_code})\n"
                f"Số dư tài khoản nguồn sau giao dịch: {format_vnd(source_before - debit_amount)} {transaction.currency}"
            ),
        )
        return completed
