"""Exercise the legacy-to-compact migration with existing financial records."""

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, select, text

from app.db.base import Base
from app.db.session import engine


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
