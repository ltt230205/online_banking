from sqlalchemy.ext.asyncio import AsyncSession

from app.common.db import execute, query, query_one
from app.repositories.rows import PayeeRow


class PayeeRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session


    async def list(self, customer_id: int) -> list[PayeeRow]:
        return await query(self.session, "SELECT * FROM fn_payee_list(:id)", {"id": customer_id}, PayeeRow)

    async def get(self, payee_id: int) -> PayeeRow | None:
        return await query_one(self.session, "SELECT * FROM fn_payee_get(:id)", {"id": payee_id}, PayeeRow)

    async def create(self, customer_id: int, nickname: str, number: str, name: str, bank_code: str, linked_account_id: int | None) -> PayeeRow:
        return await query_one(
            self.session, "SELECT * FROM fn_payee_create(:customer_id, :nickname, :number, :name, :bank_code, :linked)",
            {"customer_id": customer_id, "nickname": nickname, "number": number, "name": name, "bank_code": bank_code,
             "linked": linked_account_id}, PayeeRow,
        )

    async def soft_delete(self, payee_id: int) -> None:
        # The service records the actor and timestamp in audit_logs.
        await execute(self.session, "CALL sp_payee_soft_delete(:id)", {"id": payee_id})
