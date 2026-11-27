from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.di.ket_noi import KetNoi
from app.infrastructure.http.phu_thuoc import get_db, require_roles
from app.domain.models.nguoi_dung import UserRow
from app.application.schemas.bao_cao import CategoryExpense, MonthlyExpense, StaffDashboard, SummaryResponse


router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/staff/dashboard", response_model=StaffDashboard)
async def staff_dashboard(
    _: UserRow = Depends(require_roles("ADMIN", "EMPLOYEE")), session: AsyncSession = Depends(get_db),
):
    """Aggregate report for staff charts; no customer identities or individual account details."""
    return await KetNoi(session).bang_dieu_khien_nhan_vien().thuc_hien()


@router.get("/me/summary", response_model=SummaryResponse)
async def summary(
    user: UserRow = Depends(require_roles("CUSTOMER")), session: AsyncSession = Depends(get_db)
) -> SummaryResponse:
    return await KetNoi(session).tong_quan_tai_chinh().thuc_hien(user.id)


@router.get("/me/expenses-by-category", response_model=list[CategoryExpense])
async def expenses_by_category(
    user: UserRow = Depends(require_roles("CUSTOMER")), session: AsyncSession = Depends(get_db)
) -> list[CategoryExpense]:
    return await KetNoi(session).chi_tieu_theo_loai().thuc_hien(user.id)


@router.get("/me/monthly-expenses", response_model=list[MonthlyExpense])
async def monthly_expenses(
    user: UserRow = Depends(require_roles("CUSTOMER")), session: AsyncSession = Depends(get_db)
) -> list[MonthlyExpense]:
    return await KetNoi(session).chi_tieu_theo_thang().thuc_hien(user.id)
