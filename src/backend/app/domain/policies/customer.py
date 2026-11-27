from app.domain.errors import AppError
from app.domain.models.customer import CustomerRow


def yeu_cau_kyc_da_xac_minh(customer: CustomerRow) -> None:
    if customer.kyc_status != "VERIFIED":
        raise AppError("KYC_NOT_VERIFIED", "Customer KYC must be verified", 403)
