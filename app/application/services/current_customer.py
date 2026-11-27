from app.domain.errors import not_found
from app.domain.models.customer import CustomerRow
from app.domain.policies.customer import yeu_cau_kyc_da_xac_minh
from app.domain.ports.repositories import KhoKhachHang


class HoSoKhachHang:
    """Hồ sơ khách hàng của người đang đăng nhập."""

    def __init__(self, customers: KhoKhachHang) -> None:
        self.customers = customers

    async def lay(self, user_id: int) -> CustomerRow:
        customer = await self.customers.get_by_user_id(user_id)
        if customer is None:
            raise not_found("CUSTOMER_NOT_FOUND", "Customer profile not found")
        return customer

    async def lay_da_xac_minh(self, user_id: int) -> CustomerRow:
        customer = await self.lay(user_id)
        yeu_cau_kyc_da_xac_minh(customer)
        return customer
