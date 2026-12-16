"""Auth DTOs (spec 7.1, 11e)."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class CurrentUser(BaseModel):
    """The signed-in user, read from the Supabase JWT claims."""

    user_id: UUID
    email: str
    name: str
    avatar_url: str | None = None


class ProfileResponse(BaseModel):
    """GET /me. TODO: add my groups with net balance and member count."""

    id: UUID
    name: str
    email: str
    avatar_url: str | None
    created_at: datetime
