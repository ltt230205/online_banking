from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.repositories.rows import UserRow
from app.schemas.notification import NotificationPage, NotificationResponse, ReadAllResponse
from app.services.notification_service import NotificationService


router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("/me", response_model=NotificationPage)
async def my_notifications(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    unread_only: bool = Query(False),
    user: UserRow = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> NotificationPage:
    """The caller's in-app notifications, newest first, with the unread counter."""
    items, total, unread = await NotificationService(session).list_mine(user.id, page, page_size, unread_only)
    return NotificationPage(items=items, page=page, page_size=page_size, total=total, unread_count=unread)


@router.post("/read-all", response_model=ReadAllResponse)
async def read_all(user: UserRow = Depends(get_current_user), session: AsyncSession = Depends(get_db)) -> ReadAllResponse:
    return ReadAllResponse(marked_read=await NotificationService(session).read_all(user.id), unread_count=0)


@router.post("/{notification_id}/read", response_model=NotificationResponse)
async def read_one(notification_id: int, user: UserRow = Depends(get_current_user),
                   session: AsyncSession = Depends(get_db)) -> NotificationResponse:
    """Mark one of the caller's notifications as read (another user's id answers 404)."""
    return await NotificationService(session).mark_read(user.id, notification_id)
