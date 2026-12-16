"""Invite link routes."""

from uuid import UUID

from fastapi import APIRouter, Depends

from controller.auth_controller import get_current_user
from dto.auth_dto import CurrentUser
from dto.invites_dto import InviteLink, InvitePreview, JoinResult
from handler import invites_handler

router = APIRouter(tags=["Invites"])


@router.post("/groups/{group_id}/invite", response_model=InviteLink)
def get_invite_link(group_id: UUID, user: CurrentUser = Depends(get_current_user)):
    return invites_handler.get_link(group_id, user)


@router.post("/groups/{group_id}/invite/reset", response_model=InviteLink)
def reset_invite_link(group_id: UUID, user: CurrentUser = Depends(get_current_user)):
    return invites_handler.reset_link(group_id, user)


@router.get("/invites/{token}", response_model=InvitePreview)
def preview_invite(token: str, user: CurrentUser = Depends(get_current_user)):
    return invites_handler.preview(token, user)


@router.post("/invites/{token}/join", response_model=JoinResult)
def join_group(token: str, user: CurrentUser = Depends(get_current_user)):
    return invites_handler.join(token, user)
