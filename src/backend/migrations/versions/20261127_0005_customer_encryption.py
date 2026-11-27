"""Encrypt customer identity/phone, move uniqueness to field-scoped HMAC blind indexes.

Revision ID: 20261127_0005
Revises: 20261127_0004

Requires DATA_ENCRYPTION_KEY and DATA_HASH_KEY (same keys on upgrade and downgrade).
The two new columns and TEXT conversion were approved before this migration.
No tokens/jobs tables. Active legacy OTP hashes are retained for bounded compatibility.
"""

import hashlib
import hmac

from alembic import op
from cryptography.fernet import Fernet
import sqlalchemy as sa

from app.core.config import settings


revision = "20261127_0005"
down_revision = "20261127_0004"
branch_labels = None
depends_on = None


def _convert(encrypt: bool) -> None:
    connection = op.get_bind()
    cipher = Fernet(settings.data_encryption_key.get_secret_value().encode())
    hash_key = settings.data_hash_key.get_secret_value().encode()
    last_id = 0
    while True:
        rows = connection.execute(sa.text(
            "SELECT id, identity_number, phone FROM customers WHERE id > :last ORDER BY id LIMIT 500"
        ), {"last": last_id}).mappings().all()
        if not rows:
            break
        values = []
        for row in rows:
            data = {"id": row["id"]}
            for field in ("identity_number", "phone"):
                value = row[field]
                if encrypt:
                    data[field] = cipher.encrypt(value.encode()).decode()
                    data[field + "_hash"] = hmac.new(hash_key, (field + ":" + value).encode(), hashlib.sha256).hexdigest()
                else:
                    data[field] = cipher.decrypt(value.encode()).decode()
            values.append(data)
        assignments = "identity_number=:identity_number, phone=:phone"
        if encrypt:
            assignments += ", identity_number_hash=:identity_number_hash, phone_hash=:phone_hash"
        connection.execute(sa.text("UPDATE customers SET " + assignments + " WHERE id=:id"), values)
        last_id = rows[-1]["id"]


def upgrade() -> None:
    # DDL obtains an exclusive lock; conversion and constraints commit atomically.
    op.alter_column("customers", "identity_number", type_=sa.Text(), existing_type=sa.String(30))
    op.alter_column("customers", "phone", type_=sa.Text(), existing_type=sa.String(20))
    op.add_column("customers", sa.Column("identity_number_hash", sa.CHAR(64), nullable=True))
    op.add_column("customers", sa.Column("phone_hash", sa.CHAR(64), nullable=True))
    _convert(encrypt=True)
    for field in ("identity_number", "phone"):
        op.drop_constraint(f"uq_customers_{field}", "customers", type_="unique")
        op.alter_column("customers", field + "_hash", nullable=False)
        op.create_unique_constraint(f"uq_customers_{field}_hash", "customers", [field + "_hash"])


def downgrade() -> None:
    _convert(encrypt=False)
    for field, length in (("identity_number", 30), ("phone", 20)):
        op.drop_constraint(f"uq_customers_{field}_hash", "customers", type_="unique")
        op.drop_column("customers", field + "_hash")
        op.alter_column("customers", field, type_=sa.String(length), existing_type=sa.Text())
        op.create_unique_constraint(f"uq_customers_{field}", "customers", [field])
    # Old application code cannot verify v2 hashes without OTP_HASH_KEY. Require a
    # fresh challenge after rollback; legacy active hashes retain their original TTL.
    op.execute("UPDATE otp_codes SET consumed_at=now() WHERE code_hash LIKE 'v2$%' AND consumed_at IS NULL")
