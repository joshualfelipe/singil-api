"""History and activity logic (spec 7.1)."""

from typing import Literal
from uuid import UUID

from dto.activity_dto import ActivityCursor, ActivityPage
from dto.auth_dto import CurrentUser
from dto.history_dto import HistoryCursor, HistoryPage
from error_handlers import ApiError
from handler import auth_handler
from handler.cursor import decode_cursor, encode_cursor
from repository import activity_repository, balances_repository


def _not_a_member() -> ApiError:
    return ApiError(403, "NOT_A_MEMBER", "You're not a member of this group")


def mark_admin_actions(rows: list[dict]) -> list[dict]:
    """Flag the entries done by an admin, so everyone can see who acted."""
    admin_ids = auth_handler.admin_ids_among(list({row["actor"] for row in rows}))
    return [{**row, "by_admin": row["actor"] in admin_ids} for row in rows]


def get_history(
    group_id: UUID,
    user: CurrentUser,
    view: Literal["active", "settled"],
    cursor: str | None,
) -> HistoryPage:
    """A page of active or settled History, only items the caller is involved in (D12)."""
    keyset = decode_cursor(cursor, HistoryCursor)
    result = balances_repository.get_history_page(
        group_id,
        user.user_id,
        view == "settled",
        keyset.model_dump(mode="json") if keyset else None,
    )
    if not result["is_member"]:
        raise _not_a_member()
    page = result["page"]
    page["next_cursor"] = encode_cursor(page["next_cursor"])
    return HistoryPage.model_validate(page)


def get_activity(group_id: UUID, user: CurrentUser, cursor: str | None) -> ActivityPage:
    """A page of the audit log, only entries about things the caller is involved in (D12)."""
    keyset = decode_cursor(cursor, ActivityCursor)
    result = activity_repository.list_activity(
        group_id, user.user_id, keyset.id if keyset else None
    )
    if not result["is_member"]:
        raise _not_a_member()
    rows = result["items"]
    page_size = activity_repository.ACTIVITY_PAGE_SIZE
    shown = mark_admin_actions(rows[:page_size])
    next_cursor = {"id": shown[-1]["id"]} if len(rows) > page_size else None
    return ActivityPage(
        items=shown,
        next_cursor=encode_cursor(next_cursor),
        former_members=result["former_members"],
    )
