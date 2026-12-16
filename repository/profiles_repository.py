"""Data access for profiles (spec 5)."""

from uuid import UUID


def get_profile(user_id: UUID) -> dict | None:
    """Return the profile row, or None."""
    raise NotImplementedError  # TODO


def create_profile(
    user_id: UUID, name: str, email: str, avatar_url: str | None
) -> None:
    """Insert the profile; ignore if it exists."""
    raise NotImplementedError  # TODO
