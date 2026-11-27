import secrets

from app.application.schemas.transaction import TransferRequest
from app.application.services.current_customer import HoSoKhachHang
from app.application.services.audit_log import GhiNhatKy
from app.application.services.otp import DichVuOtp
from app.application.services.notification import GuiThongBao
from app.domain.errors import AppError, not_found
from app.domain.models.transaction import TransactionRow
from app.domain.models.user import UserRow
from app.domain.policies.transfer import INTERNAL_BANK_CODES
from app.domain.policies.formatting import format_vnd
from app.domain.ports.common import PhienGiaoDich
from app.domain.ports.repositories import KhoGiaoDich, KhoTaiKhoan


class TaoChuyenTien:
    def __init__(self, phien: PhienGiaoDich, ho_so: HoSoKhachHang, accounts: KhoTaiKhoan, transactions: KhoGiaoDich,
                 otp: DichVuOtp, nhat_ky: GhiNhatKy, thong_bao: GuiThongBao) -> None:
        self.phien = phien
        self.ho_so = ho_so
        self.accounts = accounts
        self.transactions = transactions
        self.otp = otp
        self.nhat_ky = nhat_ky
        self.thong_bao = thong_bao

    async def thuc_hien(self, user: UserRow, data: TransferRequest) -> tuple[TransactionRow, str]:
        customer = await self.ho_so.lay_da_xac_minh(user.id)
        source = await self.accounts.get(data.source_account_id)
        if source is None or source.customer_id != customer.id:
            raise not_found("ACCOUNT_NOT_FOUND", "Source account not found")
        if source.status != "ACTIVE":
            raise AppError("ACCOUNT_LOCKED", "Source account is not active", 409)
        if source.balance < data.amount:
            raise AppError("INSUFFICIENT_BALANCE", "Account balance is insufficient", 409)
        internal = data.bank_code.upper() in INTERNAL_BANK_CODES
        destination = await self.accounts.get_by_number(data.destination_account_number) if internal else None
        if internal and destination is None:
            raise not_found("ACCOUNT_NOT_FOUND", "Destination account not found")
        if destination and destination.id == source.id:
            raise AppError("SAME_ACCOUNT_TRANSFER", "Cannot transfer to the same account", 422)
        if destination and (destination.status != "ACTIVE" or destination.currency != source.currency):
            raise AppError("DESTINATION_ACCOUNT_INVALID", "Destination account is not available", 409)
        transaction = await self.transactions.create(
            code=f"TXN-{secrets.token_hex(8).upper()}", kind="INTERNAL_TRANSFER" if internal else "INTERBANK_TRANSFER",
            source_id=source.id, destination_id=destination.id if destination else None,
            destination_number=data.destination_account_number, bank_code=data.bank_code.upper(),
            destination_name=destination.customer_name if destination else None, amount=data.amount,
            currency=source.currency, description=data.description, initiated_by=user.id,
        )
        code = await self.otp.create(user_id=user.id, purpose="TRANSFER", transaction_id=transaction.id)
        await self.nhat_ky.ghi(
            user_id=user.id, action="TRANSFER_CREATED", resource_type="transactions",
            resource_id=transaction.id, after={"status": transaction.status, "amount": str(transaction.amount)},
        )
        await self.phien.commit()
        await self.thong_bao.send_otp(
            user_id=user.id, email=user.email, phone=customer.phone, purpose="TRANSFER", code=code,
            reference=f"giao dịch {transaction.transaction_code} ({format_vnd(transaction.amount)} {transaction.currency})",
        )
        return transaction, code
