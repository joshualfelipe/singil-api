"""Data access for groups and group_members (spec 5, 7.2)."""

from uuid import UUID


def create_group(name: str, user_id: UUID) -> dict:
    """Insert the group and its creator as a member in one transaction."""
    raise NotImplementedError  # TODO


def rename_group(group_id: UUID, name: str) -> dict:
    """Update the group name."""
    raise NotImplementedError  # TODO


def get_version(group_id: UUID) -> int:
    """Return groups.version (the overview ETag)."""
    raise NotImplementedError  # TODO


def is_member(group_id: UUID, user_id: UUID) -> bool:
    """Membership check for require_member."""
    raise NotImplementedError  # TODO
