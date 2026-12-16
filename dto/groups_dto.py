"""Group DTOs (spec 7.2, D21)."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, StringConstraints

GroupName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
]


class CreateGroupRequest(BaseModel):
    name: GroupName


class MemberResponse(BaseModel):
    user_id: UUID
    name: str
    avatar_url: str | None


class GroupSummary(BaseModel):
    """One row of "my groups". TODO: my_net_centavos is 0 until balances exist."""

    id: UUID
    name: str
    member_count: int
    my_net_centavos: int = 0


class GroupResponse(BaseModel):
    """TODO: POST /groups should return the group overview once it exists."""

    id: UUID
    name: str
    created_by: UUID
    version: int
    created_at: datetime
    members: list[MemberResponse]


# TODO: RenameGroupRequest, GroupOverviewResponse
