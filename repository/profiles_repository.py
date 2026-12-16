"""Data access for profiles (spec 5)."""

from uuid import UUID

from service import db_service

PROFILE_COLUMNS = "id, name, email, avatar_url, created_at"


def get_profile(user_id: UUID) -> dict | None:
    """Return the profile row, or None."""
    with db_service.get_connection() as conn:
        return conn.execute(
            f"select {PROFILE_COLUMNS} from profiles where id = %s", (user_id,)
        ).fetchone()


def create_profile(
    user_id: UUID, name: str, email: str, avatar_url: str | None
) -> None:
    """Insert the profile; ignore if it exists."""
    with db_service.get_connection() as conn:
        conn.execute(
            "insert into profiles (id, name, email, avatar_url) "
            "values (%s, %s, %s, %s) on conflict (id) do nothing",
            (user_id, name, email, avatar_url),
        )
