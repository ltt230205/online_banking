from dataclasses import replace
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError, not_found
from app.repositories.customer_repository import CustomerRepository
from app.repositories.rows import CustomerRow
from app.repositories.user_repository import UserRepository
from app.services.audit_service import add_audit
from app.core.masking import mask_identity, mask_phone
from app.services.notification_service import NotificationService


__all__ = ["CustomerService", "mask_customer", "mask_identity"]


def mask_customer(customer: CustomerRow) -> CustomerRow:
    """Staff views and exports show only the last digits of identity number and phone."""
    return replace(customer, identity_number=mask_identity(customer.identity_number), phone=mask_phone(customer.phone))


class CustomerService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.customers = CustomerRepository(session)

    async def get_for_user(self, user_id: int) -> CustomerRow:
        customer = await self.customers.get_by_user_id(user_id)
        if customer is None:
            raise not_found("CUSTOMER_NOT_FOUND", "Customer profile not found")
        return customer

    async def list_for_staff(self, *, page: int, page_size: int, kyc_status: str | None, q: str | None,
                             sort: str | None) -> tuple[list[CustomerRow], int]:
        rows, total = await self.customers.list((page - 1) * page_size, page_size, kyc_status, q, sort)
        return [mask_customer(row) for row in rows], total

    async def review_kyc(self, customer_id: int, status: str, reason: str | None, actor_id: int) -> CustomerRow:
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
        await add_audit(
            self.session, user_id=actor_id, action="KYC_APPROVED" if status == "VERIFIED" else "KYC_REJECTED",
            resource_type="customers", resource_id=customer.id, before=before,
            after={"kyc_status": updated.kyc_status, "version": updated.version},
        )
        event_type = "KYC_APPROVED" if status == "VERIFIED" else "KYC_REJECTED"
        notifications = NotificationService(self.session)
        await notifications.create_in_app(
            customer.user_id, event_type,
            "Kết quả KYC", "Hồ sơ KYC đã được duyệt." if status == "VERIFIED" else "Hồ sơ KYC bị từ chối.",
        )
        await self.session.commit()
        owner = await UserRepository(self.session).get(customer.user_id)
        if owner is not None:
            body = (
                f"Xin chào {customer.full_name},\n"
                + ("Hồ sơ KYC của bạn đã được duyệt. Bạn có thể chuyển khoản và thanh toán hóa đơn."
                   if status == "VERIFIED" else f"Hồ sơ KYC của bạn bị từ chối. Lý do: {reason}")
            )
            await notifications.send_email(
                user_id=owner.id, email=owner.email, event_type=event_type, body=body,
                subject="Hồ sơ KYC đã được duyệt" if status == "VERIFIED" else "Hồ sơ KYC bị từ chối",
            )
        return updated
