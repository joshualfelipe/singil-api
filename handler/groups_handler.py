"""Group business logic (spec 7.1, 7.2, D21)."""

from uuid import UUID

from dto.auth_dto import CurrentUser, ProfileResponse
from dto.groups_dto import (
    CreateGroupRequest,
    DeleteGroupResponse,
    DeleteGroupResult,
    GroupDetails,
    GroupOverviewResponse,
    GroupResponse,
    GroupVisibilityRequest,
    GroupVisibilityResponse,
    MemberResponse,
    TransferOwnershipRequest,
    UpdateGroupRequest,
)
from dto.mutation_dto import MutationResponse
from error_handlers import ApiError
from handler import auth_handler, balances_handler, cursor, former_members
from repository import balances_repository, groups_repository, profiles_repository


def _member_from_profile(profile: ProfileResponse) -> MemberResponse:
    return MemberResponse(
        user_id=profile.id, name=profile.name, avatar_url=profile.avatar_url
    )


def create_group(
    request: CreateGroupRequest, user: CurrentUser
) -> MutationResponse[GroupResponse]:
    """Create the group with the caller as its first member; return it and its overview."""
    auth_handler.reject_admin(user)
    # The group's created_by points at profiles, so make sure the caller has one
    profile = auth_handler.get_or_create_profile(user)
    group = groups_repository.create_group(request.name, request.currency, profile.id)
    item = GroupResponse(**group, members=[_member_from_profile(profile)])
    return MutationResponse(
        item=item, overview=build_overview(group["id"], user.user_id)
    )


def update_group(
    group_id: UUID, request: UpdateGroupRequest, user: CurrentUser
) -> MutationResponse[GroupDetails]:
    """Any member can rename or change the currency; returns the group and the fresh overview."""
    group = groups_repository.update_group(
        group_id,
        request.name,
        request.currency,
        user.user_id,
        auth_handler.is_admin(user),
    )
    if group is None:
        raise ApiError(403, "NOT_A_MEMBER", "You're not a member of this group")
    return MutationResponse(
        item=GroupDetails(**group), overview=build_overview(group_id, user.user_id)
    )


def assert_member(group_id: UUID, user_id: UUID) -> None:
    """403 unless the user belongs to the group (also for groups that do not exist)."""
    if not groups_repository.is_member(group_id, user_id):
        raise ApiError(403, "NOT_A_MEMBER", "You're not a member of this group")


def get_member_ids(group_id: UUID, user: CurrentUser) -> set[UUID]:
    """Everyone in the group; 403 unless the caller is one of them (or an admin)."""
    member_ids = groups_repository.get_member_ids(group_id)
    if user.user_id not in member_ids and not auth_handler.is_admin(user):
        raise ApiError(403, "NOT_A_MEMBER", "You're not a member of this group")
    return member_ids


def _suggested_payments(row: dict, user_id: UUID) -> list:
    """The caller's suggested payments; removes everyone's nets from the row (D12)."""
    nets = {UUID(net["user_id"]): net["net_centavos"] for net in row.pop("member_nets")}
    return balances_handler.suggested_payments_for(user_id, nets)


def build_overview(group_id: UUID, user_id: UUID) -> GroupOverviewResponse:
    """The group screen for a member, computed by get_group_overview."""
    row = balances_repository.get_group_overview(group_id, user_id)
    row["suggested_payments"] = _suggested_payments(row, user_id)
    row["next_cursor"] = cursor.encode_cursor(row["next_cursor"])
    overview = GroupOverviewResponse.model_validate(row)
    overview.former_members = former_members.for_history(
        overview.history, overview.members
    )
    return overview


def _etag(version: int, user_id: UUID) -> str:
    """The overview depends on the caller too, so the ETag does as well."""
    return f'"{version}-{user_id.hex}"'


def _etag_matches(if_none_match: str | None, etag: str) -> bool:
    if not if_none_match:
        return False
    candidates = [
        value.strip().removeprefix("W/") for value in if_none_match.split(",")
    ]
    return "*" in candidates or etag in candidates


def get_overview(
    group_id: UUID, user: CurrentUser, if_none_match: str | None = None
) -> tuple[str, GroupOverviewResponse | None]:
    """The ETag and the overview; the overview is None when the caller's copy is current.

    An unchanged groups.version costs one indexed read, with no balance computation.
    """
    version = groups_repository.get_version_if_member(group_id, user.user_id)
    if version is None:
        raise ApiError(403, "NOT_A_MEMBER", "You're not a member of this group")
    if _etag_matches(if_none_match, _etag(version, user.user_id)):
        return _etag(version, user.user_id), None
    overview = build_overview(group_id, user.user_id)
    return _etag(overview.group.version, user.user_id), overview


def _check_deletion(facts: dict, user: CurrentUser) -> None:
    """Raise unless this member (or an admin) may delete the group right now."""
    if not facts["actor_is_member"]:
        raise ApiError(403, "NOT_A_MEMBER", "You're not a member of this group")
    if facts["created_by"] != user.user_id and not auth_handler.is_admin(user):
        raise ApiError(
            403, "NOT_CREATOR", "Only the group creator can delete the group"
        )
    if facts["has_open_balance"]:
        raise ApiError(
            409,
            "BALANCE_NOT_ZERO",
            "Everyone must be settled up before deleting the group",
        )


def _check_transfer(facts: dict, user: CurrentUser, new_owner_id: UUID) -> None:
    """Raise unless the creator (or an admin) is handing the group to another member."""
    if not facts["actor_is_member"]:
        raise ApiError(403, "NOT_A_MEMBER", "You're not a member of this group")
    if facts["created_by"] != user.user_id and not auth_handler.is_admin(user):
        raise ApiError(
            403, "NOT_CREATOR", "Only the group creator can transfer ownership"
        )
    if new_owner_id == facts["created_by"]:
        raise ApiError(400, "ALREADY_OWNER", "You already own this group")
    if not facts["new_owner_is_member"]:
        raise ApiError(404, "MEMBER_NOT_FOUND", "That person isn't in this group")


def transfer_ownership(
    group_id: UUID, request: TransferOwnershipRequest, user: CurrentUser
) -> MutationResponse[GroupDetails]:
    """Creator-only: make another member the owner; returns the group and the fresh overview."""
    group = groups_repository.transfer_ownership(
        group_id,
        user.user_id,
        request.new_owner_id,
        lambda facts: _check_transfer(facts, user, request.new_owner_id),
        auth_handler.is_admin(user),
    )
    return MutationResponse(
        item=GroupDetails(**group), overview=build_overview(group_id, user.user_id)
    )


def delete_group(group_id: UUID, user: CurrentUser) -> DeleteGroupResponse:
    """Creator-only soft delete, blocked while anyone has a balance. No overview comes back."""
    groups_repository.delete_group(
        group_id,
        user.user_id,
        lambda facts: _check_deletion(facts, user),
        auth_handler.is_admin(user),
    )
    return DeleteGroupResponse(item=DeleteGroupResult(message="Group deleted."))


def set_hidden(
    group_id: UUID, request: GroupVisibilityRequest, user: CurrentUser
) -> GroupVisibilityResponse:
    """Hide or unhide the group in the caller's own list."""
    if not profiles_repository.set_hidden(group_id, user.user_id, request.hidden):
        raise ApiError(403, "NOT_A_MEMBER", "You're not a member of this group")
    return GroupVisibilityResponse(hidden=request.hidden)
