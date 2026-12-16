"""Group business logic (spec 7.1, 7.2, D21)."""

from uuid import UUID


def create_group(request, user):
    """Create the group with the caller as its first member."""
    raise NotImplementedError  # TODO


def rename_group(group_id: UUID, request, user):
    """Rename; log group.renamed activity."""
    raise NotImplementedError  # TODO


def get_overview(group_id: UUID, user, if_none_match: str | None):
    """Overview with ETag and 304 support."""
    raise NotImplementedError  # TODO
