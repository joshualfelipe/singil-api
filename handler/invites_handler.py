"""Invite link logic: the creator makes and resets the link; anyone signed in can join."""

from uuid import UUID

from dto.auth_dto import CurrentUser
from dto.invites_dto import InviteLink, InvitePreview, JoinResult
from error_handlers import ApiError
from handler import auth_handler
from repository import invites_repository


def _require_creator(group_id: UUID, user: CurrentUser) -> None:
    facts = invites_repository.get_creator_and_token(group_id)
    if facts is None:
        raise ApiError(404, "GROUP_NOT_FOUND", "That group doesn't exist")
    if facts["created_by"] != user.user_id:
        raise ApiError(
            403, "NOT_GROUP_CREATOR", "Only the group creator can share the link"
        )


def get_link(group_id: UUID, user: CurrentUser) -> InviteLink:
    _require_creator(group_id, user)
    return InviteLink(token=invites_repository.set_token(group_id, replace=False))


def reset_link(group_id: UUID, user: CurrentUser) -> InviteLink:
    _require_creator(group_id, user)
    return InviteLink(token=invites_repository.set_token(group_id, replace=True))


def _not_found() -> ApiError:
    return ApiError(404, "INVITE_NOT_FOUND", "This invite link has expired")


def preview(token: str, user: CurrentUser) -> InvitePreview:
    found = invites_repository.preview(token, user.user_id)
    if found is None:
        raise _not_found()
    return InvitePreview(
        group_name=found["name"],
        member_count=found["member_count"],
        already_member=found["already_member"],
    )


def join(token: str, user: CurrentUser) -> JoinResult:
    auth_handler.reject_admin(user)
    group_id = invites_repository.join(token, user.user_id)
    if group_id is None:
        raise _not_found()
    return JoinResult(group_id=group_id)
