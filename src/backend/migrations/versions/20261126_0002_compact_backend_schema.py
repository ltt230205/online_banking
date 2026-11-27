"""Keep only schema used by the implemented backend.

Revision ID: 20261126_0002
Revises: 20260925_0001

Existing core rows and API response columns are retained. Removed extension
tables and metadata cannot be recovered by downgrade; restore a backup for them.
"""

from alembic import op


revision = "20261126_0002"
down_revision = "20260925_0001"
branch_labels = None
depends_on = None


# Original SQL definitions allow structural downgrade without application models.
REMOVED_COLUMNS = {
    'roles': {
        'description': 'VARCHAR(255)',
        'created_at': 'TIMESTAMPTZ NOT NULL DEFAULT now()',
    },
    'users': {
        'two_factor_enabled': 'BOOLEAN NOT NULL DEFAULT false',
        'deleted_at': 'TIMESTAMPTZ',
        'deleted_by': 'BIGINT REFERENCES users(id) ON DELETE RESTRICT',
        'updated_at': 'TIMESTAMPTZ NOT NULL DEFAULT now()',
    },
    'customers': {
        'deleted_at': 'TIMESTAMPTZ',
        'deleted_by': 'BIGINT REFERENCES users(id) ON DELETE RESTRICT',
        'created_at': 'TIMESTAMPTZ NOT NULL DEFAULT now()',
        'updated_at': 'TIMESTAMPTZ NOT NULL DEFAULT now()',
    },
    'accounts': {
        'deleted_at': 'TIMESTAMPTZ',
        'deleted_by': 'BIGINT REFERENCES users(id) ON DELETE RESTRICT',
        'updated_at': 'TIMESTAMPTZ NOT NULL DEFAULT now()',
    },
    'payees': {
        'deleted_at': 'TIMESTAMPTZ',
        'deleted_by': 'BIGINT REFERENCES users(id) ON DELETE RESTRICT',
        'updated_at': 'TIMESTAMPTZ NOT NULL DEFAULT now()',
    },
    'invoices': {
        'deleted_at': 'TIMESTAMPTZ',
        'deleted_by': 'BIGINT REFERENCES users(id) ON DELETE RESTRICT',
        'created_at': 'TIMESTAMPTZ NOT NULL DEFAULT now()',
        'updated_at': 'TIMESTAMPTZ NOT NULL DEFAULT now()',
    },
    'kyc_requests': {
        'document_data': "JSONB NOT NULL DEFAULT '{}'::jsonb",
    },
    'transactions': {
        'idempotency_key': 'VARCHAR(100) CONSTRAINT uq_transactions_idempotency_key UNIQUE',
        'failure_code': 'VARCHAR(50)',
    },
    'payments': {
        'failure_reason': 'VARCHAR(500)',
    },
    'notifications': {
        'notification_type': 'VARCHAR(20) NOT NULL',
        'status': "VARCHAR(20) NOT NULL DEFAULT 'PENDING'",
        'is_read': 'BOOLEAN NOT NULL DEFAULT false',
        'read_at': 'TIMESTAMPTZ',
        'sent_at': 'TIMESTAMPTZ',
    },
    'audit_logs': {
        'ip_address': 'INET',
        'user_agent': 'VARCHAR(500)',
        'correlation_id': 'VARCHAR(100)',
    },
}


RESTORE_EXTENSION_TABLES = r"""
CREATE TABLE permissions (
    id SERIAL PRIMARY KEY,
    code VARCHAR(100) NOT NULL CONSTRAINT uq_permissions_code UNIQUE,
    resource VARCHAR(50) NOT NULL,
    action VARCHAR(30) NOT NULL,
    description VARCHAR(255),
    CONSTRAINT uq_permissions_resource_action UNIQUE (resource, action)
);
CREATE TABLE role_permissions (
    role_id SMALLINT NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    permission_id INTEGER NOT NULL REFERENCES permissions(id) ON DELETE CASCADE,
    PRIMARY KEY (role_id, permission_id)
);
CREATE TABLE refresh_tokens (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    token_hash VARCHAR(255) NOT NULL CONSTRAINT uq_refresh_tokens_token_hash UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_refresh_tokens_user_expires ON refresh_tokens(user_id, expires_at);
CREATE TABLE password_reset_tokens (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    token_hash VARCHAR(255) NOT NULL CONSTRAINT uq_password_reset_tokens_token_hash UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_password_reset_tokens_user_expires ON password_reset_tokens(user_id, expires_at);
CREATE TABLE jobs (
    id BIGSERIAL PRIMARY KEY,
    job_type VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    requested_by BIGINT REFERENCES users(id) ON DELETE RESTRICT,
    parameters JSONB NOT NULL DEFAULT '{}'::jsonb,
    result_location VARCHAR(500),
    error_message TEXT,
    progress SMALLINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    CONSTRAINT ck_jobs_valid_status CHECK (status IN ('PENDING','PROCESSING','SUCCESS','FAILED')),
    CONSTRAINT ck_jobs_valid_progress CHECK (progress >= 0 AND progress <= 100)
);
CREATE INDEX ix_jobs_status_created ON jobs(status, created_at);
CREATE INDEX ix_jobs_requested_by_created ON jobs(requested_by, created_at);
"""


def upgrade() -> None:
    for table in ("role_permissions", "permissions", "refresh_tokens", "password_reset_tokens", "jobs"):
        op.drop_table(table)
    for table, columns in REMOVED_COLUMNS.items():
        for column in columns:
            op.drop_column(table, column)
    op.create_index("ix_notifications_user_created", "notifications", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_notifications_user_created", table_name="notifications")
    for table, columns in REMOVED_COLUMNS.items():
        for column, definition in columns.items():
            if table == "notifications" and column == "notification_type":
                # Current notifications are all in-app; populate the restored NOT NULL column.
                definition += " DEFAULT 'IN_APP'"
            op.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
    op.execute("ALTER TABLE notifications ALTER COLUMN notification_type DROP DEFAULT")
    op.execute("ALTER TABLE notifications ADD CONSTRAINT ck_notifications_valid_type "
               "CHECK (notification_type IN ('EMAIL','IN_APP'))")
    op.execute("ALTER TABLE notifications ADD CONSTRAINT ck_notifications_valid_status "
               "CHECK (status IN ('PENDING','SENT','FAILED','READ'))")
    op.create_index("ix_notifications_user_read_created", "notifications", ["user_id", "is_read", "created_at"])
    op.execute(RESTORE_EXTENSION_TABLES)
