"""Group routes (spec 7)."""

from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from controller.auth_controller import get_current_user
from dto.auth_dto import CurrentUser
from dto.groups_dto import (
    CreateGroupRequest,
    DeleteGroupResponse,
    GroupDetails,
    GroupOverviewResponse,
    GroupResponse,
    GroupVisibilityRequest,
    GroupVisibilityResponse,
    UpdateGroupRequest,
    TransferOwnershipRequest,
)
from dto.mutation_dto import MutationResponse
from handler import groups_handler, idempotency

router = APIRouter(tags=["Groups"])


@router.post(
    "/groups",
    response_model=MutationResponse[GroupResponse],
    status_code=status.HTTP_201_CREATED,
)
def create_group(
    request: CreateGroupRequest,
    user: CurrentUser = Depends(get_current_user),
    idempotency_key: str | None = Header(default=None, max_length=100),
):
    return idempotency.run_once(
        user.user_id,
        "create-group",
        idempotency_key,
        lambda: groups_handler.create_group(request, user),
    )


@router.get("/groups/{group_id}/overview", response_model=GroupOverviewResponse)
def group_overview(
    group_id: UUID,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
):
    etag, overview = groups_handler.get_overview(
        group_id, user, request.headers.get("if-none-match")
    )
    headers = {"ETag": etag, "Cache-Control": "private, no-cache"}
    if overview is None:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    return JSONResponse(jsonable_encoder(overview), headers=headers)


@router.patch("/groups/{group_id}", response_model=MutationResponse[GroupDetails])
def update_group(
    group_id: UUID,
    request: UpdateGroupRequest,
    user: CurrentUser = Depends(get_current_user),
):
    return groups_handler.update_group(group_id, request, user)


@router.post(
    "/groups/{group_id}/transfer-ownership",
    response_model=MutationResponse[GroupDetails],
)
def transfer_ownership(
    group_id: UUID,
    request: TransferOwnershipRequest,
    user: CurrentUser = Depends(get_current_user),
):
    return groups_handler.transfer_ownership(group_id, request, user)


@router.delete("/groups/{group_id}", response_model=DeleteGroupResponse)
def delete_group(group_id: UUID, user: CurrentUser = Depends(get_current_user)):
    return groups_handler.delete_group(group_id, user)


@router.put("/groups/{group_id}/hidden", response_model=GroupVisibilityResponse)
def set_group_hidden(
    group_id: UUID,
    request: GroupVisibilityRequest,
    user: CurrentUser = Depends(get_current_user),
):
    """Hide or unhide the group in my own list; other members are not affected."""
    return groups_handler.set_hidden(group_id, request, user)
