"""Activity (audit log) DTOs (spec 7.1, 7.4)."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from dto.people_dto import MemberResponse


class ActivityEntry(BaseModel):
    """Who did what; before and after are the item as it was and became."""

    id: int
    action: str
    actor: UUID
    entity_id: UUID | None
    before: dict | None
    after: dict | None
    created_at: datetime
    by_admin: bool = False


class ActivityPage(BaseModel):
    """One page of the audit log, newest first; next_cursor is null on the last page."""

    items: list[ActivityEntry]
    next_cursor: str | None
    former_members: list[MemberResponse] = []


class ActivityCursor(BaseModel):
    """Where the next page starts: the id of the last entry shown."""

    id: int
