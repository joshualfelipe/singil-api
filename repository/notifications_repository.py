"""Notifications for the in-app bell."""

from uuid import UUID

from psycopg import Connection
from psycopg.types.json import Jsonb

from service import db_service

NOTIFICATION_PAGE_SIZE = 20

INSERT_SQL = """
insert into notifications (user_id, group_id, actor_id, type, data)
select r.user_id, g.id, %(actor)s, %(type)s,
       jsonb_build_object('group_name', g.name, 'actor_name', p.name) || %(data)s
from groups g
join profiles p on p.id = %(actor)s
cross join lateral (
  select unnest(%(recipients)s::uuid[]) as user_id
  union all
  select g.created_by where %(to_owner)s
) r
where g.id = %(group_id)s and r.user_id <> %(actor)s
"""

# Only groups the person is still in and that still exist: a link to anything else
# would lead nowhere.
VISIBLE_FROM = """
from notifications n
join groups g on g.id = n.group_id and g.deleted_at is null
join group_members m on m.group_id = n.group_id and m.user_id = n.user_id
where n.user_id = %(user_id)s
"""

LIST_SQL = f"""
select n.id, n.type, n.group_id, n.actor_id, n.created_at, n.read_at,
       n.data || jsonb_build_object('currency', g.currency) as data
{VISIBLE_FROM}
  and (%(before_id)s::bigint is null or n.id < %(before_id)s)
order by n.id desc
limit %(limit)s
"""

UNREAD_COUNT_SQL = (
    f"select count(*) as unread_count {VISIBLE_FROM} and n.read_at is null"
)

MARK_READ_SQL = """
update notifications set read_at = now()
where user_id = %(user_id)s and read_at is null
  and (%(ids)s::bigint[] is null or id = any(%(ids)s))
"""


def _ids(values) -> set[UUID]:
    return {UUID(str(value)) for value in values if value}


def _expense_added(after: dict) -> tuple[str, set[UUID], dict]:
    people = _ids([after.get("paid_by")] + [s["user_id"] for s in after["splits"]])
    data = {"title": after["description"], "amount_centavos": after["amount_centavos"]}
    return "expense_added", people, data


def _payment(kind: str, snapshot: dict) -> tuple[str, set[UUID], dict]:
    people = _ids([snapshot["from_user"], snapshot["to_user"]])
    return kind, people, {"amount_centavos": snapshot["amount_centavos"]}


def describe(
    action: str,
    actor: UUID,
    entity_id: UUID | None,
    before: dict | None,
    after: dict | None,
) -> tuple[str, set[UUID], dict] | None:
    """What to tell whom about an activity entry: (type, recipients, data), or None.

    The group owner is told about members who join themselves, so member_joined
    comes back with no recipients and is sent to the owner by the insert.
    """
    if action == "expense.created":
        return _expense_added(after)
    if action == "settlement.created":
        return _payment("payment_recorded", after)
    if action == "settlement.deleted":
        return _payment("payment_undone", before or after)
    if action == "group.owner_changed":
        return "ownership_transferred", _ids([entity_id]), {}
    if action == "member.added" and entity_id == actor:
        return "member_joined", set(), {}
    if action == "member.added":
        return "member_added", _ids([entity_id]), {}
    return None


def add_for_activity(
    conn: Connection,
    group_id: UUID,
    actor: UUID,
    action: str,
    entity_id: UUID | None,
    before: dict | None,
    after: dict | None,
) -> None:
    """Tell the people affected by an activity entry, on the caller's connection.

    Never the actor. Commits or rolls back together with the change itself.
    """
    event = describe(action, actor, entity_id, before, after)
    if event is None:
        return
    kind, recipients, data = event
    conn.execute(
        INSERT_SQL,
        {
            "group_id": group_id,
            "actor": actor,
            "type": kind,
            "recipients": list(recipients),
            "to_owner": kind == "member_joined",
            "data": Jsonb(data),
        },
    )


def list_notifications(user_id: UUID, before_id: int | None) -> dict:
    """One more than a page of the person's notifications, newest first, and the unread count."""
    params = {
        "user_id": user_id,
        "before_id": before_id,
        "limit": NOTIFICATION_PAGE_SIZE + 1,
    }
    with db_service.get_connection() as conn:
        items = conn.execute(LIST_SQL, params).fetchall()
        unread = conn.execute(UNREAD_COUNT_SQL, params).fetchone()["unread_count"]
    return {"items": items, "unread_count": unread}


def unread_count(user_id: UUID) -> int:
    with db_service.get_connection() as conn:
        row = conn.execute(UNREAD_COUNT_SQL, {"user_id": user_id}).fetchone()
    return row["unread_count"]


def mark_read(user_id: UUID, ids: list[int] | None) -> int:
    """Mark the given notifications (all when ids is None) as read; returns the new unread count."""
    params = {"user_id": user_id, "ids": ids}
    with db_service.get_connection() as conn:
        conn.execute(MARK_READ_SQL, params)
        return conn.execute(UNREAD_COUNT_SQL, params).fetchone()["unread_count"]
