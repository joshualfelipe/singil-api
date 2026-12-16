"""Group routes (spec 7)."""

from uuid import UUID

from fastapi import APIRouter, Depends, status

from controller.auth_controller import get_current_user
from dto.auth_dto import CurrentUser
from dto.groups_dto import CreateGroupRequest, GroupOverviewResponse, GroupResponse
from dto.mutation_dto import MutationResponse
from handler import groups_handler

router = APIRouter(tags=["Groups"])


@router.post(
    "/groups",
    response_model=MutationResponse[GroupResponse],
    status_code=status.HTTP_201_CREATED,
)
def create_group(
    request: CreateGroupRequest, user: CurrentUser = Depends(get_current_user)
):
    return groups_handler.create_group(request, user)


@router.get("/groups/{group_id}/overview", response_model=GroupOverviewResponse)
def group_overview(group_id: UUID, user: CurrentUser = Depends(get_current_user)):
    return groups_handler.get_overview(group_id, user)


# TODO: PATCH /groups/{id}
