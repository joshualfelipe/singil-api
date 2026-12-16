"""History rows: expenses and settlements, as the people involved see them (spec 7.1)."""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from dto.expenses_dto import SplitType
from dto.people_dto import MemberResponse


class ExpenseHistoryItem(BaseModel):
    type: Literal["expense"]
    id: UUID
    description: str
    amount_centavos: int
    paid_by: UUID
    expense_date: date
    split_type: SplitType
    note: str | None
    my_share_centavos: int
    created_at: datetime
    updated_at: datetime


class SettlementHistoryItem(BaseModel):
    type: Literal["settlement"]
    id: UUID
    from_user: UUID
    to_user: UUID
    amount_centavos: int
    settled_on: date
    created_by: UUID
    created_at: datetime


HistoryItem = Annotated[
    ExpenseHistoryItem | SettlementHistoryItem, Field(discriminator="type")
]


class HistoryPage(BaseModel):
    """One page of History; next_cursor is an opaque string, null on the last page."""

    items: list[HistoryItem]
    next_cursor: str | None
    former_members: list[MemberResponse] = []


class HistoryCursor(BaseModel):
    """Where the next page starts: the keyset of the last row shown."""

    item_date: date
    created_at: datetime
    id: UUID
