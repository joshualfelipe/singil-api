"""Member logic (spec D3, 8)."""

from uuid import UUID

from config import settings
from dto.auth_dto import CurrentUser
from dto.members_dto import (
    AddMemberRequest,
    AddMemberResult,
    LeaveGroupResponse,
    LeaveGroupResult,
    RemoveMemberResult,
)
from dto.mutation_dto import MutationResponse
from error_handlers import ApiError
from handler import auth_handler, groups_handler
from repository import members_repository

NEUTRAL_MESSAGE = "If that email has a Singil account, they are now in the group."


def add_member(
    group_id: UUID, request: AddMemberRequest, user: CurrentUser
) -> MutationResponse[AddMemberResult]:
    """Add by email; the message is the same whether or not the email has an account."""
    if request.email.lower() in settings.admin_email_list:
        raise ApiError(403, "ADMIN_CANNOT_JOIN", "Admin accounts can't be in groups")
    result = members_repository.add_member_by_email(
        group_id, user.user_id, request.email, auth_handler.is_admin(user)
    )
    if not result["actor_is_member"]:
        raise ApiError(403, "NOT_A_MEMBER", "You're not a member of this group")
    overview = groups_handler.build_overview(group_id, user.user_id)
    return MutationResponse(
        item=AddMemberResult(message=NEUTRAL_MESSAGE), overview=overview
    )


def _require_member(facts: dict) -> None:
    if not facts["actor_is_member"]:
        raise ApiError(403, "NOT_A_MEMBER", "You're not a member of this group")


def _require_zero_balance(facts: dict, message: str) -> None:
    if facts["net_centavos"] != 0:
        raise ApiError(409, "BALANCE_NOT_ZERO", message)


def _check_removal(facts: dict, user: CurrentUser, target_id: UUID) -> None:
    """Raise unless the creator (or an admin) may remove this member right now."""
    _require_member(facts)
    if facts["created_by"] != user.user_id and not auth_handler.is_admin(user):
        raise ApiError(
            403, "NOT_GROUP_CREATOR", "Only the group creator can remove members"
        )
    if target_id == facts["created_by"]:
        raise ApiError(
            400, "CANNOT_REMOVE_CREATOR", "The group creator can't be removed"
        )
    if facts["target_name"] is None:
        raise ApiError(404, "MEMBER_NOT_FOUND", "That person is not in the group")
    _require_zero_balance(
        facts, "Settle up with this person before removing them from the group"
    )


def _check_leaving(facts: dict, user_id: UUID) -> None:
    """Raise unless this member may leave right now."""
    _require_member(facts)
    if facts["created_by"] == user_id:
        raise ApiError(
            400, "CREATOR_CANNOT_LEAVE", "The group creator can't leave the group"
        )
    _require_zero_balance(facts, "Settle up before leaving the group")


def remove_member(
    group_id: UUID, target_id: UUID, user: CurrentUser
) -> MutationResponse[RemoveMemberResult]:
    """Creator-only; blocked while the person has a balance in the group."""
    facts = members_repository.remove_member(
        group_id,
        user.user_id,
        target_id,
        lambda facts: _check_removal(facts, user, target_id),
        auth_handler.is_admin(user),
    )
    overview = groups_handler.build_overview(group_id, user.user_id)
    message = f"{facts['target_name']} was removed from the group."
    return MutationResponse(item=RemoveMemberResult(message=message), overview=overview)


def leave_group(group_id: UUID, user: CurrentUser) -> LeaveGroupResponse:
    """A member leaves; blocked while they have a balance. No overview comes back."""
    members_repository.leave_group(
        group_id, user.user_id, lambda facts: _check_leaving(facts, user.user_id)
    )
    return LeaveGroupResponse(item=LeaveGroupResult(message="You left the group."))
