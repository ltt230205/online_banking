from datetime import date, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.db import execute, query, query_one, scalar
from app.repositories.rows import CustomerRow


class CustomerRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session


    async def get_by_user_id(self, user_id: int) -> CustomerRow | None:
        return await query_one(self.session, "SELECT * FROM fn_customer_get_by_user_id(:user_id)", {"user_id": user_id}, CustomerRow)

    async def get(self, customer_id: int) -> CustomerRow | None:
        return await query_one(self.session, "SELECT * FROM fn_customer_get(:id)", {"id": customer_id}, CustomerRow)

    async def identity_exists(self, identity_number: str) -> bool:
        return bool(await scalar(self.session, "SELECT fn_customer_identity_exists(:identity)", {"identity": identity_number}))

    async def next_code(self) -> str:
        return await scalar(self.session, "SELECT fn_customer_next_code()")

    async def create(self, user_id: int, code: str, name: str, dob: date, identity: str, phone: str, address: str | None) -> CustomerRow:
        return await query_one(
            self.session, "SELECT * FROM fn_customer_create(:user_id, :code, :name, :dob, :identity, :phone, :address)",
            {"user_id": user_id, "code": code, "name": name, "dob": dob, "identity": identity, "phone": phone, "address": address},
            CustomerRow,
        )

    async def list(self, offset: int, limit: int, kyc_status: str | None = None) -> list[CustomerRow]:
        return await query(
            self.session, "SELECT * FROM fn_customer_list(:offset, :limit, :kyc_status)",
            {"offset": offset, "limit": limit, "kyc_status": kyc_status}, CustomerRow,
        )

    async def update_kyc(self, customer: CustomerRow, status: str, verified_at: datetime | None) -> CustomerRow | None:
        version = await scalar(
            self.session, "SELECT fn_customer_update_kyc(:id, :version, :status, :verified_at)",
            {"id": customer.id, "version": customer.version, "status": status, "verified_at": verified_at},
        )
        return await self.get(customer.id) if version is not None else None

    async def close_pending_kyc(self, customer_id: int, status: str, actor_id: int, reason: str | None) -> None:
        await execute(
            self.session, "CALL sp_kyc_close_pending(:customer_id, :status, :actor_id, :reason)",
            {"customer_id": customer_id, "status": status, "actor_id": actor_id, "reason": reason},
        )
