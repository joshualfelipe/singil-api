"""Admin logic: every group, the whole-group ledger, and "view as a member"."""

from uuid import UUID

from dto.activity_dto import ActivityCursor, ActivityPage
from dto.admin_dto import AdminGroupList, AdminLedger
from dto.auth_dto import CurrentUser
from dto.groups_dto import GroupOverviewResponse
from dto.history_dto import HistoryPage
from error_handlers import ApiError
from handler import activity_handler, groups_handler
from handler.cursor import decode_cursor, encode_cursor
from repository import activity_repository, admin_repository


def _group_not_found() -> ApiError:
    return ApiError(404, "GROUP_NOT_FOUND", "That group doesn't exist")


def list_groups(search: str) -> AdminGroupList:
    return AdminGroupList(items=admin_repository.list_groups(search.strip()))


def get_ledger(group_id: UUID, page: int) -> AdminLedger:
    ledger = admin_repository.get_ledger(group_id, page)
    if ledger is None:
        raise _group_not_found()
    return AdminLedger.model_validate(ledger)


def get_activity(group_id: UUID, cursor: str | None) -> ActivityPage:
    keyset = decode_cursor(cursor, ActivityCursor)
    size = activity_repository.ACTIVITY_PAGE_SIZE
    result = admin_repository.list_activity(
        group_id, keyset.id if keyset else None, size + 1
    )
    rows = result["items"]
    shown = activity_handler.mark_admin_actions(rows[:size])
    next_cursor = {"id": shown[-1]["id"]} if len(rows) > size else None
    return ActivityPage(
        items=shown,
        next_cursor=encode_cursor(next_cursor),
        former_members=result["former_members"],
    )


def _as_member(group_id: UUID, member_id: UUID) -> CurrentUser:
    """A stand-in for this member, so the member screens can be reused as they are."""
    if not admin_repository.is_group_member(group_id, member_id):
        raise ApiError(404, "MEMBER_NOT_FOUND", "That person isn't in this group")
    return CurrentUser(user_id=member_id, email="", name="")


def overview_as(group_id: UUID, member_id: UUID) -> GroupOverviewResponse:
    _as_member(group_id, member_id)
    return groups_handler.build_overview(group_id, member_id)


def history_as(
    group_id: UUID, member_id: UUID, view: str, cursor: str | None
) -> HistoryPage:
    member = _as_member(group_id, member_id)
    return activity_handler.get_history(group_id, member, view, cursor)
