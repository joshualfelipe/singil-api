"""Settlement logic (spec 6, D23)."""

from uuid import UUID

from dto.auth_dto import CurrentUser
from dto.mutation_dto import MutationResponse
from dto.settlements_dto import SettlementRequest, SettlementResponse
from error_handlers import ApiError
from handler import groups_handler
from repository import settlements_repository
from service import clock


def _check_parties(
    request: SettlementRequest, member_ids: set[UUID], user: CurrentUser
) -> None:
    if request.from_user == request.to_user:
        raise ApiError(400, "SAME_PERSON", "Pick two different people.")
    if not {request.from_user, request.to_user} <= member_ids:
        raise ApiError(
            400, "MEMBER_NOT_IN_GROUP", "Both people must be members of the group"
        )
    if user.user_id not in (request.from_user, request.to_user):
        raise ApiError(
            403, "NOT_INVOLVED", "You can only record payments you made or received"
        )


def _mutation(settlement: dict, user: CurrentUser) -> MutationResponse:
    overview = groups_handler.build_overview(settlement["group_id"], user.user_id)
    return MutationResponse(item=SettlementResponse(**settlement), overview=overview)


def create_settlement(
    group_id: UUID, request: SettlementRequest, user: CurrentUser
) -> MutationResponse[SettlementResponse]:
    """Record a payment between two members, one of them the caller."""
    member_ids = groups_handler.get_member_ids(group_id, user.user_id)
    _check_parties(request, member_ids, user)
    settlement = settlements_repository.insert_settlement(
        group_id,
        {
            "from_user": request.from_user,
            "to_user": request.to_user,
            "amount_centavos": request.amount_centavos,
            "settled_on": request.settled_on or clock.today(),
            "created_by": user.user_id,
        },
    )
    return _mutation(settlement, user)


def undo_settlement(
    settlement_id: UUID, user: CurrentUser
) -> MutationResponse[SettlementResponse]:
    """Soft delete a settlement the caller is part of; balances and History reopen."""
    settlement = settlements_repository.get_settlement(settlement_id)
    if settlement is None or settlement["deleted_at"] is not None:
        raise ApiError(404, "NOT_FOUND", "This item no longer exists")
    if user.user_id not in (settlement["from_user"], settlement["to_user"]):
        raise ApiError(403, "NOT_INVOLVED", "You're not part of this payment")
    undone = settlements_repository.soft_delete(settlement_id, user.user_id, settlement)
    if undone is None:  # someone undid it a moment ago
        raise ApiError(404, "NOT_FOUND", "This item no longer exists")
    return _mutation(undone, user)
