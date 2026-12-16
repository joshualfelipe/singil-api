"""Settlement routes (spec 7.2)."""

from uuid import UUID

from fastapi import APIRouter, Depends, Header, status

from controller.auth_controller import get_current_user
from dto.auth_dto import CurrentUser
from dto.mutation_dto import MutationResponse
from dto.settlements_dto import (
    SettleAllRequest,
    SettlementRequest,
    SettlementResponse,
)
from handler import idempotency, settlements_handler

router = APIRouter(tags=["Settlements"])


@router.post(
    "/groups/{group_id}/settlements",
    response_model=MutationResponse[SettlementResponse],
    status_code=status.HTTP_201_CREATED,
)
def create_settlement(
    group_id: UUID,
    request: SettlementRequest | SettleAllRequest,
    user: CurrentUser = Depends(get_current_user),
    idempotency_key: str | None = Header(default=None, max_length=100),
):
    """Record a payment, or settle the whole balance with one person."""
    return idempotency.run_once(
        user.user_id,
        f"create-settlement-{group_id}",
        idempotency_key,
        lambda: settlements_handler.record_settlement(group_id, request, user),
    )


@router.delete(
    "/settlements/{settlement_id}", response_model=MutationResponse[SettlementResponse]
)
def undo_settlement(settlement_id: UUID, user: CurrentUser = Depends(get_current_user)):
    return settlements_handler.undo_settlement(settlement_id, user)
