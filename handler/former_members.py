"""Names of people who left the group but still appear in old items (D12).

Only people already named in the caller's own visible items are looked up, so
nobody the caller was not involved with is exposed.
"""

from uuid import UUID

from dto.history_dto import HistoryItem
from dto.people_dto import MemberResponse
from repository import profiles_repository


def _people_in(items: list[HistoryItem]) -> set[UUID]:
    people = set()
    for item in items:
        if item.type == "expense":
            people.add(item.paid_by)
        else:
            people |= {item.from_user, item.to_user}
    return people


def for_history(
    items: list[HistoryItem], members: list[MemberResponse]
) -> list[MemberResponse]:
    """Profiles of people in `items` who are not in `members`; no query when there are none."""
    missing = _people_in(items) - {member.user_id for member in members}
    if not missing:
        return []
    rows = profiles_repository.get_names(list(missing))
    return [MemberResponse(**row) for row in rows]
