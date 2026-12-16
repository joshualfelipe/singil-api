"""A person shown by name: current members and people who have left (D12)."""

from uuid import UUID

from pydantic import BaseModel


class MemberResponse(BaseModel):
    user_id: UUID
    name: str
    avatar_url: str | None
