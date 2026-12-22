"""Admin routes: only for emails on ADMIN_EMAILS."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from controller.auth_controller import get_admin_user
from dto.activity_dto import ActivityPage
from dto.admin_dto import AdminGroupList, AdminLedger
from dto.auth_dto import CurrentUser
from dto.groups_dto import GroupOverviewResponse
from dto.history_dto import HistoryPage
from handler import admin_handler

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/groups", response_model=AdminGroupList)
def list_groups(q: str = "", _: CurrentUser = Depends(get_admin_user)):
    return admin_handler.list_groups(q)


@router.get("/groups/{group_id}", response_model=AdminLedger)
def group_ledger(
    group_id: UUID, page: int = Query(0, ge=0), _: CurrentUser = Depends(get_admin_user)
):
    return admin_handler.get_ledger(group_id, page)


@router.get("/groups/{group_id}/activity", response_model=ActivityPage)
def group_activity(
    group_id: UUID, cursor: str | None = None, _: CurrentUser = Depends(get_admin_user)
):
    return admin_handler.get_activity(group_id, cursor)


@router.get(
    "/groups/{group_id}/as/{member_id}/overview", response_model=GroupOverviewResponse
)
def overview_as_member(
    group_id: UUID, member_id: UUID, _: CurrentUser = Depends(get_admin_user)
):
    return admin_handler.overview_as(group_id, member_id)


@router.get("/groups/{group_id}/as/{member_id}/history", response_model=HistoryPage)
def history_as_member(
    group_id: UUID,
    member_id: UUID,
    view: Literal["active", "settled"] = "active",
    cursor: str | None = None,
    _: CurrentUser = Depends(get_admin_user),
):
    return admin_handler.history_as(group_id, member_id, view, cursor)
