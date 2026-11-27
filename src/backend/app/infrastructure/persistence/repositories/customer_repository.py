from __future__ import annotations

from datetime import date, datetime
from dataclasses import replace

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.persistence.sql import execute, order_clause, query, query_one, scalar, search_clause, update_versioned, where
from app.domain.models.customer import CustomerRow
from app.infrastructure.security.encryption import blind_index, decrypt_field, encrypt_field


def _decrypt(row: CustomerRow | None) -> CustomerRow | None:
    return replace(row, identity_number=decrypt_field(row.identity_number), phone=decrypt_field(row.phone)) if row else None


class CustomerRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_user_id(self, user_id: int) -> CustomerRow | None:
        return _decrypt(await query_one(self.session, "SELECT * FROM customers WHERE user_id=:user_id AND is_deleted=false", {"user_id": user_id}, CustomerRow))

    async def get(self, customer_id: int) -> CustomerRow | None:
        return _decrypt(await query_one(self.session, "SELECT * FROM customers WHERE id=:id AND is_deleted=false", {"id": customer_id}, CustomerRow))

    async def identity_exists(self, identity_number: str) -> bool:
        return bool(await scalar(self.session, "SELECT EXISTS(SELECT 1 FROM customers WHERE identity_number_hash=:identity)", {"identity": blind_index(identity_number, "identity_number")}))

    async def next_code(self) -> str:
        """Call in the same transaction as ``create``: the lock is held until commit or rollback."""
        await execute(self.session, "SELECT pg_advisory_xact_lock(hashtext('customers.customer_code'))")
        next_id = int(await scalar(self.session, "SELECT COALESCE(MAX(id), 0) + 1 FROM customers") or 1)
        return f"CUS{next_id:06d}"

    async def create(self, user_id: int, code: str, name: str, dob: date, identity: str, phone: str, address: str | None) -> CustomerRow:
        customer_id = await scalar(
            self.session,
            "INSERT INTO customers(user_id, customer_code, full_name, date_of_birth, identity_number, phone, "
            "identity_number_hash, phone_hash, address, kyc_status) "
            "VALUES (:user_id, :code, :name, :dob, :identity, :phone, :identity_hash, :phone_hash, :address, 'PENDING') RETURNING id",
            {"user_id": user_id, "code": code, "name": name, "dob": dob, "identity": encrypt_field(identity),
             "phone": encrypt_field(phone), "identity_hash": blind_index(identity, "identity_number"),
             "phone_hash": blind_index(phone, "phone"), "address": address},
        )
        await execute(self.session, "INSERT INTO kyc_requests(customer_id, status) VALUES (:id, 'PENDING')", {"id": customer_id})
        return await self.get(customer_id)

    SORT_COLUMNS = {
        "id": "id", "customer_code": "customer_code", "full_name": "full_name", "kyc_status": "kyc_status",
        "kyc_verified_at": "kyc_verified_at", "date_of_birth": "date_of_birth",
    }
    SEARCH_COLUMNS = ("customer_code", "full_name", "address")

    async def list(self, offset: int, limit: int, kyc_status: str | None = None, q: str | None = None,
                   sort: str | None = None) -> tuple[list[CustomerRow], int]:
        clause, params = where({"kyc_status": kyc_status}, {"kyc_status": "kyc_status"})
        conditions = ["is_deleted=false"] + ([clause.removeprefix(" WHERE ")] if clause else [])
        search, search_params = search_clause(q, self.SEARCH_COLUMNS)
        if search:
            conditions.append(search)
            params.update(search_params)
        filters = " WHERE " + " AND ".join(conditions)
        total = int(await scalar(self.session, "SELECT COUNT(*) FROM customers" + filters, params) or 0)
        order = order_clause(sort, self.SORT_COLUMNS, "id", "id")
        rows = await query(self.session, "SELECT * FROM customers" + filters + order + " OFFSET :offset LIMIT :limit",
                           {**params, "offset": offset, "limit": limit}, CustomerRow)
        return [_decrypt(row) for row in rows], total

    async def get_by_codes(self, codes: list[str]) -> dict[str, CustomerRow]:
        if not codes:
            return {}
        rows = await query(self.session, "SELECT * FROM customers WHERE customer_code = ANY(:codes) AND is_deleted=false",
                           {"codes": codes}, CustomerRow)
        return {row.customer_code: _decrypt(row) for row in rows}

    async def update_kyc(self, customer: CustomerRow, status: str, verified_at: datetime | None) -> CustomerRow | None:
        version = await update_versioned(self.session, "customers", customer.id, customer.version, {"kyc_status": status, "kyc_verified_at": verified_at})
        return await self.get(customer.id) if version is not None else None

    async def close_pending_kyc(self, customer_id: int, status: str, actor_id: int, reason: str | None) -> None:
        await execute(
            self.session,
            "UPDATE kyc_requests SET status=:status, reviewed_by=:actor_id, reviewed_at=now(), rejection_reason=:reason "
            "WHERE id=(SELECT id FROM kyc_requests WHERE customer_id=:customer_id AND status='PENDING' "
            "ORDER BY submitted_at DESC LIMIT 1 FOR UPDATE)",
            {"status": status, "actor_id": actor_id, "reason": reason, "customer_id": customer_id},
        )
