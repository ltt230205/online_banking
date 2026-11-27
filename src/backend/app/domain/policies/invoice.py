from app.domain.errors import AppError


def yeu_cau_hoa_don_thanh_toan_duoc(status: str) -> None:
    if status == "PAID":
        raise AppError("INVOICE_ALREADY_PAID", "Invoice is already paid", 409)
    if status != "UNPAID":
        raise AppError("INVOICE_NOT_PAYABLE", "Invoice is not payable", 409)
