"""Admin DTOs: the whole-group ledger an admin sees without being a member."""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from dto.expenses_dto import SplitType
from dto.groups_dto import Currency, GroupDetails
from dto.people_dto import MemberResponse


class AdminGroupSummary(BaseModel):
    id: UUID
    name: str
    currency: Currency = "PHP"
    owner_name: str
    member_count: int
    total_spent_centavos: int
    created_at: datetime


class AdminGroupList(BaseModel):
    items: list[AdminGroupSummary]


class AdminSplit(BaseModel):
    user_id: UUID
    share_centavos: int


class AdminExpenseItem(BaseModel):
    type: Literal["expense"]
    id: UUID
    description: str
    amount_centavos: int
    paid_by: UUID
    expense_date: date
    split_type: SplitType
    note: str | None
    splits: list[AdminSplit]
    created_at: datetime
    updated_at: datetime


class AdminSettlementItem(BaseModel):
    type: Literal["settlement"]
    id: UUID
    from_user: UUID
    to_user: UUID
    amount_centavos: int
    settled_on: date
    created_by: UUID
    created_at: datetime


AdminItem = Annotated[
    AdminExpenseItem | AdminSettlementItem, Field(discriminator="type")
]


class AdminMember(MemberResponse):
    net_centavos: int


class AdminLedger(BaseModel):
    """Everything in the group, newest first; net_centavos is positive when owed."""

    group: GroupDetails
    members: list[AdminMember]
    former_members: list[MemberResponse] = []
    total_spent_centavos: int
    items: list[AdminItem]
    has_more: bool
