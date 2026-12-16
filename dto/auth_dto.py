"""Auth DTOs (spec 7.1, 11e)."""

from uuid import UUID

from pydantic import BaseModel


class CurrentUser(BaseModel):
    """The signed-in user, read from the Supabase JWT claims."""

    user_id: UUID
    email: str
    name: str
    avatar_url: str | None = None


# TODO: ProfileResponse for GET /me
