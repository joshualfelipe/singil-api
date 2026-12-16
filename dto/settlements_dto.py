"""Settlement DTOs (spec 6, 7.2, 7.4)."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field

from dto.expenses_dto import MAX_AMOUNT_CENTAVOS


class SettlementRequest(BaseModel):
    """Record a payment. settled_on defaults to today in the app time zone."""

    from_user: UUID
    to_user: UUID
    amount_centavos: int = Field(ge=1, le=MAX_AMOUNT_CENTAVOS)
    settled_on: date | None = None


class SettlementResponse(BaseModel):
    id: UUID
    group_id: UUID
    from_user: UUID
    to_user: UUID
    amount_centavos: int
    settled_on: date
    created_by: UUID
    created_at: datetime
    deleted_at: datetime | None = None
