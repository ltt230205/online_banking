# Values mirror the CHECK constraints of the schema; tests/integration/test_security_cache.py
# compares them with pg_constraint so a migration cannot silently drift from this list.
TRANSACTION_TYPES = ("DEPOSIT", "WITHDRAWAL", "INTERNAL_TRANSFER", "INTERBANK_TRANSFER", "BILL_PAYMENT", "FEE", "REVERSAL")
TRANSACTION_STATUSES = ("PENDING", "OTP_REQUIRED", "PROCESSING", "SUCCESS", "FAILED", "CANCELLED")
SERVICE_TYPES = ("ELECTRICITY", "WATER", "INTERNET", "PHONE")
INVOICE_STATUSES = ("UNPAID", "PENDING", "PAID", "OVERDUE", "CANCELLED")
ACCOUNT_TYPES = ("CHECKING", "SAVINGS")
KYC_STATUSES = ("NOT_SUBMITTED", "PENDING", "VERIFIED", "REJECTED")
# Interbank codes are served by the mock gateway; any other code is also accepted by the API.
EXTERNAL_BANKS = (("VCB", "Vietcombank"), ("TCB", "Techcombank"), ("ACB", "ACB"), ("MBB", "MB Bank"), ("BIDV", "BIDV"))
