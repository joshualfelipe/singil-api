"""Notification routes for the in-app bell."""

from fastapi import APIRouter, Depends

from controller.auth_controller import get_current_user
from dto.auth_dto import CurrentUser
from dto.notifications_dto import MarkReadRequest, NotificationPage, UnreadCount
from handler import notifications_handler

router = APIRouter(tags=["Notifications"])


@router.get("/me/notifications", response_model=NotificationPage)
def list_notifications(
    cursor: str | None = None, user: CurrentUser = Depends(get_current_user)
):
    return notifications_handler.list_notifications(user, cursor)


@router.get("/me/notifications/unread-count", response_model=UnreadCount)
def unread_count(user: CurrentUser = Depends(get_current_user)):
    return notifications_handler.get_unread_count(user)


@router.post("/me/notifications/read", response_model=UnreadCount)
def mark_read(
    request: MarkReadRequest | None = None,
    user: CurrentUser = Depends(get_current_user),
):
    return notifications_handler.mark_read(user, request or MarkReadRequest())
