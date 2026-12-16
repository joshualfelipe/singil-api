"""History and activity logic (spec 7.1)."""

from typing import Literal
from uuid import UUID

from dto.auth_dto import CurrentUser
from dto.history_dto import HistoryCursor, HistoryPage
from error_handlers import ApiError
from handler.cursor import decode_cursor, encode_cursor
from repository import balances_repository


def _not_a_member() -> ApiError:
    return ApiError(403, "NOT_A_MEMBER", "You're not a member of this group")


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


def get_activity(group_id: UUID, user, cursor: str | None):
    """Paginated audit log."""
    raise NotImplementedError  # TODO
