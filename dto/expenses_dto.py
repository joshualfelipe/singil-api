"""Expense DTOs (spec 5, 6, 7.2, D22)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

SplitType = Literal["equal", "exact", "percent", "shares"]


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


# TODO: ExpenseRequest: description, amount_centavos, paid_by, expense_date, split_type, participants, note (max 500)
# TODO: ExpenseResponse with splits; PATCH adds expected_updated_at
