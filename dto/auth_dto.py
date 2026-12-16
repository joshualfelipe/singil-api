"""Auth DTOs (spec 7.1, 11e)."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from dto.groups_dto import GroupSummary


class CurrentUser(BaseModel):
    """The signed-in user, read from the Supabase JWT claims."""

    user_id: UUID
    email: str
    name: str
    avatar_url: str | None = None


class ProfileResponse(BaseModel):
    """A row of profiles."""

    id: UUID
    name: str
    email: str
    avatar_url: str | None
    created_at: datetime


class MeResponse(ProfileResponse):
    """GET /me: the profile plus my groups."""

    groups: list[GroupSummary]
