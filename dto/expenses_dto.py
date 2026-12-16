"""Expense DTOs (spec 5, 6, 7.2, D22)."""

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


# TODO: ExpenseRequest: description, amount_centavos, paid_by, expense_date, split_type, participants, note (max 500)
# TODO: ExpenseResponse with splits; PATCH adds expected_updated_at
