from decimal import Decimal


class InterbankGateway:
    """Cổng liên ngân hàng giả lập: luôn trả thành công."""

    def transfer(self, *, transaction_code: str, account_number: str, bank_code: str, amount: Decimal) -> dict[str, object]:
        return {"success": True, "reference": f"EXT-{transaction_code}"}
