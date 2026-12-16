"""Member logic (spec D3, 8)."""

from uuid import UUID

from dto.auth_dto import CurrentUser
from dto.members_dto import AddMemberRequest, AddMemberResult
from dto.mutation_dto import MutationResponse
from error_handlers import ApiError
from handler import groups_handler
from repository import members_repository

NEUTRAL_MESSAGE = "If that email has a Singil account, they are now in the group."


def add_member(
    group_id: UUID, request: AddMemberRequest, user: CurrentUser
) -> MutationResponse[AddMemberResult]:
    """Add by email; the message is the same whether or not the email has an account."""
    result = members_repository.add_member_by_email(
        group_id, user.user_id, request.email
    )
    if not result["actor_is_member"]:
        raise ApiError(403, "NOT_A_MEMBER", "You're not a member of this group")
    overview = groups_handler.build_overview(group_id, user.user_id)
    return MutationResponse(
        item=AddMemberResult(message=NEUTRAL_MESSAGE), overview=overview
    )
