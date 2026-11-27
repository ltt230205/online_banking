"""Password reset/change and optional login 2FA.

Revision ID: 20261127_0003
Revises: 20261126_0002

* users.two_factor_enabled: per-user opt-in for LOGIN_2FA OTP (existing users: false).
* users.password_changed_at: JWTs issued before this instant are rejected (existing users: NULL,
  so their current tokens stay valid).
* Partial index on otp_codes(code_hash) for active PASSWORD_RESET tokens: reset requests look the
  token up by its HMAC. Reset tokens reuse otp_codes; no new table.
"""

from alembic import op


revision = "20261127_0003"
down_revision = "20261126_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE users ADD COLUMN two_factor_enabled BOOLEAN NOT NULL DEFAULT false")
    op.execute("ALTER TABLE users ADD COLUMN password_changed_at TIMESTAMPTZ")
    op.execute(
        "CREATE INDEX ix_otp_codes_active_password_reset ON otp_codes (code_hash) "
        "WHERE purpose = 'PASSWORD_RESET' AND consumed_at IS NULL"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_otp_codes_active_password_reset")
    op.execute("ALTER TABLE users DROP COLUMN password_changed_at")
    op.execute("ALTER TABLE users DROP COLUMN two_factor_enabled")
