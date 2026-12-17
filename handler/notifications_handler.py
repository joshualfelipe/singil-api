"""Notification logic for the in-app bell."""

from dto.auth_dto import CurrentUser
from dto.notifications_dto import (
    MarkReadRequest,
    NotificationCursor,
    NotificationPage,
    UnreadCount,
)
from handler.cursor import decode_cursor, encode_cursor
from repository import notifications_repository


def list_notifications(user: CurrentUser, cursor: str | None) -> NotificationPage:
    """A page of the caller's notifications, newest first."""
    keyset = decode_cursor(cursor, NotificationCursor)
    result = notifications_repository.list_notifications(
        user.user_id, keyset.id if keyset else None
    )
    page_size = notifications_repository.NOTIFICATION_PAGE_SIZE
    rows = result["items"]
    shown = rows[:page_size]
    next_cursor = {"id": shown[-1]["id"]} if len(rows) > page_size else None
    return NotificationPage(
        items=shown,
        next_cursor=encode_cursor(next_cursor),
        unread_count=result["unread_count"],
    )


def get_unread_count(user: CurrentUser) -> UnreadCount:
    return UnreadCount(unread_count=notifications_repository.unread_count(user.user_id))


def mark_read(user: CurrentUser, request: MarkReadRequest) -> UnreadCount:
    """Mark some or all of the caller's notifications as read."""
    count = notifications_repository.mark_read(user.user_id, request.ids)
    return UnreadCount(unread_count=count)
