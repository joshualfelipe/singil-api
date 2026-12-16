"""Data access for members (spec D3)."""

from uuid import UUID


def find_profile_by_email(email: str) -> dict | None:
    """Look up an existing user by email."""
    raise NotImplementedError  # TODO


def add_member(group_id: UUID, user_id: UUID) -> None:
    """Insert into group_members."""
    raise NotImplementedError  # TODO


def list_members(group_id: UUID) -> list[dict]:
    """Members with profile fields."""
    raise NotImplementedError  # TODO
