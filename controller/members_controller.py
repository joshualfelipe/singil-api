"""Member routes (spec 7.2)."""

from uuid import UUID

from fastapi import APIRouter, Depends

from controller.auth_controller import get_current_user
from dto.auth_dto import CurrentUser
from dto.members_dto import (
    AddMemberRequest,
    AddMemberResult,
    LeaveGroupResponse,
    RemoveMemberResult,
)
from dto.mutation_dto import MutationResponse
from handler import members_handler

router = APIRouter(tags=["Members"])


@router.post(
    "/groups/{group_id}/members", response_model=MutationResponse[AddMemberResult]
)
def add_member(
    group_id: UUID,
    request: AddMemberRequest,
    user: CurrentUser = Depends(get_current_user),
):
    return members_handler.add_member(group_id, request, user)


# Declared before /members/{user_id} so that "me" is not read as a user id
@router.delete("/groups/{group_id}/members/me", response_model=LeaveGroupResponse)
def leave_group(group_id: UUID, user: CurrentUser = Depends(get_current_user)):
    return members_handler.leave_group(group_id, user)


@router.delete(
    "/groups/{group_id}/members/{user_id}",
    response_model=MutationResponse[RemoveMemberResult],
)
def remove_member(
    group_id: UUID,
    user_id: UUID,
    user: CurrentUser = Depends(get_current_user),
):
    return members_handler.remove_member(group_id, user_id, user)
