"""Giới hạn và cột của file nhập hóa đơn."""

IMPORT_MAX_BYTES = 2 * 1024 * 1024
IMPORT_MAX_ROWS = 5000
IMPORT_COLUMNS = ("customer_code", "invoice_code", "provider_code", "service_type", "customer_reference",
                  "billing_period", "amount", "due_date")
REQUIRED_COLUMNS = frozenset(IMPORT_COLUMNS) - {"billing_period"}
