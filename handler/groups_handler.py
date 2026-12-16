"""Group business logic (spec 7.1, 7.2, D21)."""

from uuid import UUID

from dto.auth_dto import CurrentUser, ProfileResponse
from dto.groups_dto import CreateGroupRequest, GroupResponse, MemberResponse
from handler import auth_handler
from repository import groups_repository


def _member_from_profile(profile: ProfileResponse) -> MemberResponse:
    return MemberResponse(
        user_id=profile.id, name=profile.name, avatar_url=profile.avatar_url
    )


def create_group(request: CreateGroupRequest, user: CurrentUser) -> GroupResponse:
    """Create the group with the caller as its first member."""
    # The group's created_by points at profiles, so make sure the caller has one
    profile = auth_handler.get_or_create_profile(user)
    group = groups_repository.create_group(request.name, profile.id)
    return GroupResponse(**group, members=[_member_from_profile(profile)])


def rename_group(group_id: UUID, request, user):
    """Rename; log group.renamed activity."""
    raise NotImplementedError  # TODO


def get_overview(group_id: UUID, user, if_none_match: str | None):
    """Overview with ETag and 304 support."""
    raise NotImplementedError  # TODO
