"""History and activity queries (spec 6, 7.1)."""

import json
from uuid import UUID

from psycopg import Connection
from psycopg.types.json import Jsonb


def _json(value: dict | None) -> Jsonb | None:
    """A dict as jsonb; UUIDs, dates and datetimes are stored as text."""
    if value is None:
        return None
    return Jsonb(value, dumps=lambda data: json.dumps(data, default=str))


def log_activity(
    conn: Connection,
    group_id: UUID,
    actor: UUID,
    action: str,
    entity_id: UUID | None,
    before: dict | None,
    after: dict | None,
) -> None:
    """Add an activity_log row on the caller's connection, so it commits with the change."""
    conn.execute(
        "insert into activity_log (group_id, actor, action, entity_id, before, after) "
        "values (%s, %s, %s, %s, %s, %s)",
        (group_id, actor, action, entity_id, _json(before), _json(after)),
    )


def list_history(
    group_id: UUID, user_id: UUID, view: str, cursor: str | None
) -> list[dict]:
    """Active or settled items the user is involved in."""
    raise NotImplementedError  # TODO


def list_activity(group_id: UUID, user_id: UUID, cursor: str | None) -> list[dict]:
    """Audit log page."""
    raise NotImplementedError  # TODO
