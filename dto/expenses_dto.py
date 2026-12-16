"""Expense DTOs (spec 5, 6, 7.2, D22)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    Field,
    StringConstraints,
    field_validator,
)

SplitType = Literal["equal", "exact", "percent", "shares"]

MAX_AMOUNT_CENTAVOS = 1_000_000_000  # ₱10,000,000

Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class Participant(BaseModel):
    """Someone taking part in an expense.

    value is centavos for exact, a percent for percent, a weight for shares;
    equal ignores it.
    """

    user_id: UUID
    value: Decimal | None = None


class HistoryItem(BaseModel):
    """One row of History, seen by someone involved in it. TODO: settlements join later."""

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


class ExpenseRequest(BaseModel):
    """Create an expense. expense_date defaults to today in the app time zone."""

    description: Description
    amount_centavos: int = Field(ge=1, le=MAX_AMOUNT_CENTAVOS)
    paid_by: UUID
    expense_date: date | None = None
    split_type: SplitType
    participants: list[Participant] = Field(min_length=1)
    note: Note | None = None

    @field_validator("note")
    @classmethod
    def blank_note_is_none(cls, note: str | None) -> str | None:
        return note or None


class SplitResponse(BaseModel):
    user_id: UUID
    share_centavos: int


class ExpenseResponse(BaseModel):
    id: UUID
    group_id: UUID
    description: str
    amount_centavos: int
    paid_by: UUID
    expense_date: date
    split_type: SplitType
    note: str | None
    created_by: UUID
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None = None
    splits: list[SplitResponse]


class ExpenseUpdateRequest(ExpenseRequest):
    """Edit an expense. expected_updated_at is the updated_at the editor last saw (409 if stale).

    A missing expense_date keeps the date it already has.
    """

    expected_updated_at: AwareDatetime
