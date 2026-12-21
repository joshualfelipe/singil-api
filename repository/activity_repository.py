"""History and activity queries (spec 6, 7.1)."""

import json
from uuid import UUID

from psycopg import Connection
from psycopg.types.json import Jsonb

from repository import notifications_repository
from service import db_service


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
    notifications_repository.add_for_activity(
        conn, group_id, actor, action, entity_id, before, after
    )


ACTIVITY_PAGE_SIZE = 10

# An entry is visible to me if it is about a group-wide event, or if I paid for or
# took part in the expense (or sent or received the settlement) before or after the
# change (D12). The snapshots hold everything needed, so no joins.
LIST_ACTIVITY_SQL = """
with member as (
  select 1 from group_members m join groups g on g.id = m.group_id
  where m.group_id = %(group_id)s and m.user_id = %(user_id)s and g.deleted_at is null
),
visible as (
  select a.id, a.action, a.actor, a.entity_id, a.before, a.after, a.created_at
  from activity_log a
  where a.group_id = %(group_id)s
    and exists (select 1 from member)
    and (%(before_id)s::bigint is null or a.id < %(before_id)s)
    and (
      a.action in ('member.added', 'member.removed', 'member.left', 'group.renamed',
                   'group.currency_changed', 'group.owner_changed')
      or exists (
        select 1 from (values (a.before), (a.after)) as snapshot(item)
        where item->>'paid_by' = %(me)s
           or item->>'from_user' = %(me)s
           or item->>'to_user' = %(me)s
           or item->'splits' @> jsonb_build_array(jsonb_build_object('user_id', %(me)s)))
    )
  order by a.id desc
  limit %(limit)s
),
-- everyone named in these entries: the actor, the member added or removed, and
-- anyone inside the before/after snapshots (payer, payment parties, splits)
referenced as (
  select v.actor as user_id from visible v
  union
  select v.entity_id from visible v
  where v.action in ('member.added', 'member.removed', 'member.left')
  union
  select (found #>> '{}')::uuid
  from visible v
  cross join lateral (values (v.before), (v.after)) as snapshot(item)
  cross join unnest(array['paid_by', 'from_user', 'to_user', 'user_id']) as key
  cross join lateral jsonb_path_query(snapshot.item, ('$.**.' || key)::jsonpath) as found
)
select exists (select 1 from member) as is_member,
       coalesce(jsonb_agg(to_jsonb(visible) order by visible.id desc),
                '[]'::jsonb) as items,
       (select coalesce(jsonb_agg(
                 jsonb_build_object('user_id', p.id, 'name', p.name,
                                    'avatar_url', p.avatar_url) order by p.name),
                 '[]'::jsonb)
        from profiles p
        where p.id in (select user_id from referenced)
          and not exists (select 1 from group_members m
                          where m.group_id = %(group_id)s and m.user_id = p.id)
       ) as former_members
from visible
"""


def list_activity(group_id: UUID, user_id: UUID, before_id: int | None) -> dict:
    """One more than a page of the entries the user may see, newest first.

    Returns is_member and items; the extra row tells the caller whether another page
    follows. One query, which also checks membership.
    """
    params = {
        "group_id": group_id,
        "user_id": user_id,
        "me": str(user_id),
        "before_id": before_id,
        "limit": ACTIVITY_PAGE_SIZE + 1,
    }
    with db_service.get_connection() as conn:
        return conn.execute(LIST_ACTIVITY_SQL, params).fetchone()
