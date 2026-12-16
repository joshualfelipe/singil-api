"""Data access for idempotency keys: the saved reply to a create request."""

from uuid import UUID

from psycopg.types.json import Jsonb

from service import db_service


def find(user_id: UUID, key: str) -> dict | None:
    """The reply saved under this key in the last 24 hours, if any."""
    with db_service.get_connection() as conn:
        row = conn.execute(
            "select response from idempotency_keys "
            "where user_id = %s and key = %s and created_at > now() - interval '24 hours'",
            (user_id, key),
        ).fetchone()
    return row["response"] if row else None


def save(user_id: UUID, key: str, response: dict) -> None:
    """Keep the reply; an expired row under the same key is replaced."""
    with db_service.get_connection() as conn:
        conn.execute(
            "insert into idempotency_keys (user_id, key, response) values (%s, %s, %s) "
            "on conflict (user_id, key) do update "
            "set response = excluded.response, created_at = now()",
            (user_id, key, Jsonb(response)),
        )
