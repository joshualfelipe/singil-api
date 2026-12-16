"""Group DTOs (spec 7.2, D21)."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, StringConstraints

from dto.balances_dto import PairwiseBalance, SuggestedPayment
from dto.expenses_dto import HistoryItem

GroupName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
]


class CreateGroupRequest(BaseModel):
    name: GroupName


class RenameGroupRequest(BaseModel):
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


class GroupDetails(BaseModel):
    id: UUID
    name: str
    created_by: UUID
    version: int
    created_at: datetime


class GroupResponse(GroupDetails):
    """The group and its members; POST /groups returns it as the mutation item."""

    members: list[MemberResponse]


class GroupOverviewResponse(BaseModel):
    """Everything the group screen shows, from one request (spec 7.1)."""

    group: GroupDetails
    members: list[MemberResponse]
    my_net_centavos: int
    my_balances: list[PairwiseBalance]
    suggested_payments: list[SuggestedPayment]
    history: list[HistoryItem]
    settled_count: int
    next_cursor: str | None
