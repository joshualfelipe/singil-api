"""Notification DTOs for the in-app bell."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class NotificationResponse(BaseModel):
    """One thing that happened in a group; read_at is null while unread."""

    id: int
    type: str
    group_id: UUID
    actor_id: UUID
    data: dict
    created_at: datetime
    read_at: datetime | None


class NotificationPage(BaseModel):
    """One page, newest first; next_cursor is null on the last page."""

    items: list[NotificationResponse]
    next_cursor: str | None
    unread_count: int


class UnreadCount(BaseModel):
    unread_count: int


class MarkReadRequest(BaseModel):
    """The notifications to mark as read; leave ids out to mark them all."""

    ids: list[int] | None = Field(default=None, max_length=100)


class NotificationCursor(BaseModel):
    """Where the next page starts: the id of the last notification shown."""

    id: int
