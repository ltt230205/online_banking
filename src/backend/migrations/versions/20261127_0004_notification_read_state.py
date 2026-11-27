"""In-app notification read state.

Revision ID: 20261127_0004
Revises: 20261127_0003

* notifications.read_at: when the user read it; NULL = unread. ``is_read`` is derived from it in
  the API instead of being stored, so the two can never disagree. Existing rows stay unread.
* Partial index on unread notifications per user for the unread filter and counter.
"""

from alembic import op


revision = "20261127_0004"
down_revision = "20261127_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE notifications ADD COLUMN read_at TIMESTAMPTZ")
    op.execute("CREATE INDEX ix_notifications_user_unread ON notifications (user_id, created_at) WHERE read_at IS NULL")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_notifications_user_unread")
    op.execute("ALTER TABLE notifications DROP COLUMN read_at")
