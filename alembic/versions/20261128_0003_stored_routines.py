"""Move repository SQL into stored functions and procedures.

Revision ID: 20261128_0003
Revises: 20261126_0002
"""

from pathlib import Path

from alembic import op


revision = "20261128_0003"
down_revision = "20261126_0002"
branch_labels = None
depends_on = None


SQL_FILE = Path(__file__).resolve().parents[1] / "sql" / "20261128_0003_routines.sql"

ROUTINES = (
    "FUNCTION fn_health_check",
    "FUNCTION fn_user_get",
    "FUNCTION fn_user_get_by_username",
    "FUNCTION fn_user_find_duplicate",
    "FUNCTION fn_user_list",
    "FUNCTION fn_role_get_by_name",
    "FUNCTION fn_user_create",
    "PROCEDURE sp_user_set_last_login",
    "FUNCTION fn_customer_get_by_user_id",
    "FUNCTION fn_customer_get",
    "FUNCTION fn_customer_identity_exists",
    "FUNCTION fn_customer_next_code",
    "FUNCTION fn_customer_create",
    "FUNCTION fn_customer_list",
    "FUNCTION fn_customer_update_kyc",
    "PROCEDURE sp_kyc_close_pending",
    "FUNCTION fn_account_list_for_customer",
    "FUNCTION fn_account_list",
    "FUNCTION fn_account_get",
    "FUNCTION fn_account_get_by_number",
    "FUNCTION fn_account_lock",
    "FUNCTION fn_account_set_balance",
    "PROCEDURE sp_entry_add",
    "FUNCTION fn_statement_rows",
    "FUNCTION fn_statement_previous_entry",
    "FUNCTION fn_payee_list",
    "FUNCTION fn_payee_get",
    "FUNCTION fn_payee_create",
    "PROCEDURE sp_payee_soft_delete",
    "FUNCTION fn_transaction_get",
    "FUNCTION fn_transaction_get_for_update",
    "FUNCTION fn_transaction_create",
    "FUNCTION fn_transaction_set_status",
    "FUNCTION fn_transaction_count",
    "FUNCTION fn_transaction_list",
    "FUNCTION fn_invoice_list",
    "FUNCTION fn_invoice_get",
    "FUNCTION fn_invoice_get_for_update",
    "FUNCTION fn_invoice_mark_paid",
    "FUNCTION fn_payment_get",
    "FUNCTION fn_payment_get_for_update",
    "FUNCTION fn_payment_create",
    "FUNCTION fn_payment_complete",
    "PROCEDURE sp_otp_create",
    "FUNCTION fn_otp_latest_unconsumed",
    "PROCEDURE sp_otp_increment_failed",
    "PROCEDURE sp_otp_consume",
    "PROCEDURE sp_notification_create",
    "PROCEDURE sp_audit_create",
    "FUNCTION fn_audit_list",
    "FUNCTION fn_report_summary",
    "FUNCTION fn_report_expenses_by_category",
    "FUNCTION fn_report_monthly_expenses",
    "FUNCTION fn_report_admin_transactions",
)


def upgrade() -> None:
    # Driver-level execution: the script holds several statements and no bind parameters.
    op.get_bind().exec_driver_sql(SQL_FILE.read_text(encoding="utf-8"))


def downgrade() -> None:
    for routine in reversed(ROUTINES):
        op.execute(f"DROP {routine}")
