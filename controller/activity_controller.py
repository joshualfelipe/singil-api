"""History and activity routes (spec 7.1)."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends

from controller.auth_controller import get_current_user
from dto.activity_dto import ActivityPage
from dto.auth_dto import CurrentUser
from dto.history_dto import HistoryPage
from handler import activity_handler

router = APIRouter(tags=["History"])


@router.get("/groups/{group_id}/history", response_model=HistoryPage)
def group_history(
    group_id: UUID,
    view: Literal["active", "settled"] = "active",
    cursor: str | None = None,
    user: CurrentUser = Depends(get_current_user),
):
    return activity_handler.get_history(group_id, user, view, cursor)


@router.get("/groups/{group_id}/activity", response_model=ActivityPage)
def group_activity(
    group_id: UUID,
    cursor: str | None = None,
    user: CurrentUser = Depends(get_current_user),
):
    return activity_handler.get_activity(group_id, user, cursor)
