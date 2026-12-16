"""Balance DTOs (spec 6)."""

from uuid import UUID

from pydantic import BaseModel


class PairwiseBalance(BaseModel):
    """My running balance with one other member; positive means they owe me."""

    user_id: UUID
    balance_centavos: int


class SuggestedPayment(BaseModel):
    from_user: UUID
    to_user: UUID
    amount_centavos: int
