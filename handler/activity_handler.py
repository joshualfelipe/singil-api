"""History and activity logic (spec 7.1)."""

from uuid import UUID


def get_history(group_id: UUID, user, view: str, cursor: str | None):
    """Paginated active or settled history."""
    raise NotImplementedError  # TODO


def get_activity(group_id: UUID, user, cursor: str | None):
    """Paginated audit log."""
    raise NotImplementedError  # TODO
