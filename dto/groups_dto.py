"""Group DTOs (spec 7.2, D21)."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, StringConstraints

from dto.balances_dto import PairwiseBalance, SuggestedPayment
from dto.history_dto import HistoryItem
from dto.people_dto import MemberResponse

GroupName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
]


Currency = Literal["PHP", "USD", "JPY", "SGD", "TWD", "THB"]


class CreateGroupRequest(BaseModel):
    name: GroupName
    currency: Currency = "PHP"


class DeleteGroupResult(BaseModel):
    message: str


class DeleteGroupResponse(BaseModel):
    """No overview: the group is gone for everyone."""

    item: DeleteGroupResult


class UpdateGroupRequest(BaseModel):
    """The new name, and optionally a new currency (None keeps the current one)."""

    name: GroupName
    currency: Currency | None = None


class TransferOwnershipRequest(BaseModel):
    new_owner_id: UUID


class GroupSummary(BaseModel):
    """One row of "my groups"; my_net_centavos is positive when I am owed."""

    id: UUID
    name: str
    created_by: UUID
    currency: Currency = "PHP"
    member_count: int
    my_net_centavos: int = 0
    hidden: bool = False


class GroupVisibilityRequest(BaseModel):
    hidden: bool


class GroupVisibilityResponse(BaseModel):
    hidden: bool


class GroupDetails(BaseModel):
    id: UUID
    name: str
    created_by: UUID
    currency: Currency = "PHP"
    version: int
    created_at: datetime


class GroupResponse(GroupDetails):
    """The group and its members; POST /groups returns it as the mutation item."""

    members: list[MemberResponse]


class GroupOverviewResponse(BaseModel):
    """Everything the group screen shows, from one request (spec 7.1)."""

    group: GroupDetails
    members: list[MemberResponse]
    former_members: list[MemberResponse] = []
    my_net_centavos: int
    total_spent_centavos: int = 0
    my_balances: list[PairwiseBalance]
    suggested_payments: list[SuggestedPayment]
    history: list[HistoryItem]
    settled_count: int
    next_cursor: str | None
