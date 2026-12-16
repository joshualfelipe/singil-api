"""Group business logic (spec 7.1, 7.2, D21)."""

import base64
import json
from uuid import UUID

from dto.auth_dto import CurrentUser, ProfileResponse
from dto.groups_dto import (
    CreateGroupRequest,
    GroupDetails,
    GroupOverviewResponse,
    GroupResponse,
    MemberResponse,
    RenameGroupRequest,
)
from dto.mutation_dto import MutationResponse
from error_handlers import ApiError
from handler import auth_handler, balances_handler
from repository import balances_repository, groups_repository


def _member_from_profile(profile: ProfileResponse) -> MemberResponse:
    return MemberResponse(
        user_id=profile.id, name=profile.name, avatar_url=profile.avatar_url
    )


def create_group(
    request: CreateGroupRequest, user: CurrentUser
) -> MutationResponse[GroupResponse]:
    """Create the group with the caller as its first member; return it and its overview."""
    # The group's created_by points at profiles, so make sure the caller has one
    profile = auth_handler.get_or_create_profile(user)
    group = groups_repository.create_group(request.name, profile.id)
    item = GroupResponse(**group, members=[_member_from_profile(profile)])
    return MutationResponse(
        item=item, overview=build_overview(group["id"], user.user_id)
    )


def rename_group(
    group_id: UUID, request: RenameGroupRequest, user: CurrentUser
) -> MutationResponse[GroupDetails]:
    """Any member can rename; returns the group and the fresh overview."""
    group = groups_repository.rename_group(group_id, request.name, user.user_id)
    if group is None:
        raise ApiError(403, "NOT_A_MEMBER", "You're not a member of this group")
    return MutationResponse(
        item=GroupDetails(**group), overview=build_overview(group_id, user.user_id)
    )


def assert_member(group_id: UUID, user_id: UUID) -> None:
    """403 unless the user belongs to the group (also for groups that do not exist)."""
    if not groups_repository.is_member(group_id, user_id):
        raise ApiError(403, "NOT_A_MEMBER", "You're not a member of this group")


def get_member_ids(group_id: UUID, user_id: UUID) -> set[UUID]:
    """Everyone in the group; 403 unless the caller is one of them."""
    member_ids = groups_repository.get_member_ids(group_id)
    if user_id not in member_ids:
        raise ApiError(403, "NOT_A_MEMBER", "You're not a member of this group")
    return member_ids


def _encode_cursor(cursor: dict | None) -> str | None:
    """An opaque string for the keyset of the last history row shown."""
    if cursor is None:
        return None
    return base64.urlsafe_b64encode(json.dumps(cursor).encode()).decode()


def _suggested_payments(row: dict, user_id: UUID) -> list:
    """The caller's suggested payments; removes everyone's nets from the row (D12)."""
    nets = {UUID(net["user_id"]): net["net_centavos"] for net in row.pop("member_nets")}
    return balances_handler.suggested_payments_for(user_id, nets)


def build_overview(group_id: UUID, user_id: UUID) -> GroupOverviewResponse:
    """The group screen for a member, computed by get_group_overview."""
    row = balances_repository.get_group_overview(group_id, user_id)
    row["suggested_payments"] = _suggested_payments(row, user_id)
    row["next_cursor"] = _encode_cursor(row["next_cursor"])
    return GroupOverviewResponse.model_validate(row)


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
