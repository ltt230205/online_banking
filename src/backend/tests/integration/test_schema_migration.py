"""Exercise the legacy-to-compact migration with existing financial records."""

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, select, text

from app.infrastructure.persistence.base import Base
from app.infrastructure.persistence.database import engine


def financial_snapshot():
    with engine.connect() as connection:
        return {
            name: connection.execute(
                select(Base.metadata.tables[name]).order_by(Base.metadata.tables[name].c.id)
            ).all()
            for name in ("accounts", "transactions", "transaction_entries", "invoices", "payments")
        }


def test_compact_migration_preserves_financial_rows():
    before = financial_snapshot()
    config = Config("alembic.ini")
    try:
        command.downgrade(config, "20260925_0001")
        legacy = inspect(engine)
        assert "permissions" in legacy.get_table_names()
        assert "deleted_by" in {column["name"] for column in legacy.get_columns("accounts")}
        with engine.begin() as connection:
            connection.execute(text(
                "INSERT INTO permissions(code, resource, action) VALUES ('test:legacy','test','legacy')"
            ))
    finally:
        command.upgrade(config, "head")

    assert financial_snapshot() == before
    compact = inspect(engine)
    names = set(compact.get_table_names()) - {"alembic_version"}
    assert names == set(Base.metadata.tables)
    for name in names:
        assert {column["name"] for column in compact.get_columns(name)} == set(Base.metadata.tables[name].columns.keys())
    assert "ix_notifications_user_created" in {index["name"] for index in compact.get_indexes("notifications")}


def test_deleted_payee_keeps_actor_in_audit(client, customer_headers):
    payee = client.get("/api/v1/payees", headers=customer_headers).json()[0]
    assert client.delete(f"/api/v1/payees/{payee['id']}", headers=customer_headers).status_code == 204
    with engine.connect() as connection:
        assert connection.execute(text("SELECT is_deleted FROM payees WHERE id=:id"), {"id": payee["id"]}).scalar_one()
        event = connection.execute(text(
            "SELECT u.username, a.created_at FROM audit_logs a JOIN users u ON u.id=a.user_id "
            "WHERE a.action='PAYEE_DELETED' AND a.resource_id=:id"
        ), {"id": str(payee["id"])}).one()
        assert event.username == "customer1"
        assert event.created_at is not None


def test_password_security_migration_round_trip():
    config = Config("alembic.ini")
    with engine.connect() as connection:
        users_before = connection.execute(text("SELECT id, username, password_hash FROM users ORDER BY id")).all()
    try:
        command.downgrade(config, "20261126_0002")
        columns = {column["name"] for column in inspect(engine).get_columns("users")}
        assert {"two_factor_enabled", "password_changed_at"}.isdisjoint(columns)
    finally:
        command.upgrade(config, "head")
    columns = {column["name"]: column for column in inspect(engine).get_columns("users")}
    assert columns["two_factor_enabled"]["nullable"] is False and columns["password_changed_at"]["nullable"] is True
    with engine.connect() as connection:
        assert connection.execute(text("SELECT id, username, password_hash FROM users ORDER BY id")).all() == users_before
        assert connection.execute(text("SELECT count(*) FROM users WHERE two_factor_enabled")).scalar_one() == 0


def test_notification_read_state_migration_round_trip():
    config = Config("alembic.ini")
    with engine.begin() as connection:
        connection.execute(text("UPDATE notifications SET read_at=now() WHERE id=(SELECT min(id) FROM notifications)"))
        before = connection.execute(text("SELECT id, user_id, event_type, content FROM notifications ORDER BY id")).all()
    try:
        command.downgrade(config, "20261127_0003")
        assert "read_at" not in {column["name"] for column in inspect(engine).get_columns("notifications")}
    finally:
        command.upgrade(config, "head")
    with engine.connect() as connection:
        assert connection.execute(text("SELECT id, user_id, event_type, content FROM notifications ORDER BY id")).all() == before
        # Read state is not recoverable after a downgrade: every row comes back unread.
        assert connection.execute(text("SELECT count(*) FROM notifications WHERE read_at IS NOT NULL")).scalar_one() == 0
