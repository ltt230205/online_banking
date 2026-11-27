from datetime import UTC, datetime

from app.application.services.audit_log import GhiNhatKy
from app.application.services.notification import GuiThongBao
from app.domain.errors import AppError, not_found
from app.domain.models.customer import CustomerRow
from app.domain.ports.common import PhienGiaoDich
from app.domain.ports.repositories import KhoKhachHang, KhoNguoiDung


class DuyetKyc:
    def __init__(self, phien: PhienGiaoDich, customers: KhoKhachHang, users: KhoNguoiDung, nhat_ky: GhiNhatKy,
                 thong_bao: GuiThongBao) -> None:
        self.phien = phien
        self.customers = customers
        self.users = users
        self.nhat_ky = nhat_ky
        self.thong_bao = thong_bao

    async def thuc_hien(self, customer_id: int, status: str, reason: str | None, actor_id: int) -> CustomerRow:
        customer = await self.customers.get(customer_id)
        if customer is None:
            raise not_found("CUSTOMER_NOT_FOUND", "Customer not found")
        if status == "REJECTED" and not reason:
            raise AppError("REJECTION_REASON_REQUIRED", "Rejection reason is required", 422)
        before = {"kyc_status": customer.kyc_status, "version": customer.version}
        updated = await self.customers.update_kyc(customer, status, datetime.now(UTC) if status == "VERIFIED" else None)
        if updated is None:
            raise AppError("VERSION_CONFLICT", "Customer was modified concurrently", 409)
        await self.customers.close_pending_kyc(customer.id, "APPROVED" if status == "VERIFIED" else "REJECTED", actor_id, reason)
        await self.nhat_ky.ghi(
            user_id=actor_id, action="KYC_APPROVED" if status == "VERIFIED" else "KYC_REJECTED",
            resource_type="customers", resource_id=customer.id, before=before,
            after={"kyc_status": updated.kyc_status, "version": updated.version},
        )
        event_type = "KYC_APPROVED" if status == "VERIFIED" else "KYC_REJECTED"
        await self.thong_bao.create_in_app(
            customer.user_id, event_type,
            "Kết quả KYC", "Hồ sơ KYC đã được duyệt." if status == "VERIFIED" else "Hồ sơ KYC bị từ chối.",
        )
        await self.phien.commit()
        owner = await self.users.get(customer.user_id)
        if owner is not None:
            body = (
                f"Xin chào {customer.full_name},\n"
                + ("Hồ sơ KYC của bạn đã được duyệt. Bạn có thể chuyển khoản và thanh toán hóa đơn."
                   if status == "VERIFIED" else f"Hồ sơ KYC của bạn bị từ chối. Lý do: {reason}")
            )
            await self.thong_bao.send_email(
                user_id=owner.id, email=owner.email, event_type=event_type, body=body,
                subject="Hồ sơ KYC đã được duyệt" if status == "VERIFIED" else "Hồ sơ KYC bị từ chối",
            )
        return updated
