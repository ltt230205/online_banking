from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.di.ket_noi import KetNoi
from app.infrastructure.http.phu_thuoc import get_current_user, get_db
from app.domain.models.nguoi_dung import UserRow
from app.application.schemas.khach_hang import CustomerResponse
from app.domain.policies.che_du_lieu import mask_identity


router = APIRouter(prefix="/customers", tags=["Customers"])


@router.get("/me", response_model=CustomerResponse)
async def get_me(user: UserRow = Depends(get_current_user), session: AsyncSession = Depends(get_db)) -> CustomerResponse:
    customer = await KetNoi(session).xem_ho_so().thuc_hien(user.id)
    result = CustomerResponse.model_validate(customer)
    return result.model_copy(update={"identity_number": mask_identity(customer.identity_number)})
