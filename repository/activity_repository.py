"""History and activity queries (spec 6, 7.1)."""

from uuid import UUID


def list_history(
    group_id: UUID, user_id: UUID, view: str, cursor: str | None
) -> list[dict]:
    """Active or settled items the user is involved in."""
    raise NotImplementedError  # TODO


def list_activity(group_id: UUID, user_id: UUID, cursor: str | None) -> list[dict]:
    """Audit log page."""
    raise NotImplementedError  # TODO


def log_activity(
    group_id: UUID,
    actor: UUID,
    action: str,
    entity_id: UUID | None,
    before: dict | None,
    after: dict | None,
) -> None:
    """Write an activity_log row."""
    raise NotImplementedError  # TODO
