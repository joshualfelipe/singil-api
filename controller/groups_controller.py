"""Group routes (spec 7)."""

from fastapi import APIRouter, Depends, status

from controller.auth_controller import get_current_user
from dto.auth_dto import CurrentUser
from dto.groups_dto import CreateGroupRequest, GroupResponse
from handler import groups_handler

router = APIRouter(tags=["Groups"])


@router.post(
    "/groups", response_model=GroupResponse, status_code=status.HTTP_201_CREATED
)
def create_group(
    request: CreateGroupRequest, user: CurrentUser = Depends(get_current_user)
):
    return groups_handler.create_group(request, user)


# TODO: GET /groups/{id}/overview (ETag)
# TODO: PATCH /groups/{id}
