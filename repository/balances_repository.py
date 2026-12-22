"""Balance queries (spec 6, 7.1)."""

from uuid import UUID

from psycopg.types.json import Jsonb

from service import db_service


def get_group_overview(group_id: UUID, user_id: UUID) -> dict:
    """Call the get_group_overview SQL function; it returns the whole screen as jsonb."""
    with db_service.get_connection() as conn:
        row = conn.execute(
            "select get_group_overview(%s, %s) as overview, "
            "(select currency from groups where id = %s) as currency, "
            "(select coalesce(sum(amount_centavos), 0) from expenses "
            "where group_id = %s and deleted_at is null) as total_spent",
            (group_id, user_id, group_id, group_id),
        ).fetchone()
    overview = row["overview"]
    overview["group"]["currency"] = row["currency"]
    overview["total_spent_centavos"] = row["total_spent"]
    return overview


HISTORY_PAGE_SIZE = 10

# The page, plus the profiles of people in its items who have left the group, so the
# screen can still name them. Still one statement, so one round trip.
HISTORY_PAGE_SQL = """
with page as (
  select get_history_page(%(group_id)s, %(user_id)s, %(settled)s, %(cursor)s,
                          %(limit)s) as page
),
referenced as (
  select (item->>key)::uuid as user_id
  from page,
       jsonb_array_elements(page.page->'items') as item,
       unnest(array['paid_by', 'from_user', 'to_user']) as key
  where item->>key is not null
)
select exists (select 1 from group_members m join groups g on g.id = m.group_id
               where m.group_id = %(group_id)s and m.user_id = %(user_id)s
                 and g.deleted_at is null) as is_member,
       page.page || jsonb_build_object('former_members', (
         select coalesce(jsonb_agg(
           jsonb_build_object('user_id', p.id, 'name', p.name,
                              'avatar_url', p.avatar_url) order by p.name),
           '[]'::jsonb)
         from profiles p
         where p.id in (select user_id from referenced)
           and not exists (select 1 from group_members m
                           where m.group_id = %(group_id)s and m.user_id = p.id)
       )) as page
from page
"""


def get_history_page(
    group_id: UUID, user_id: UUID, settled: bool, cursor: dict | None
) -> dict:
    """One page of active (or settled) items the user is involved in.

    Returns is_member and page ({items, next_cursor}); one query for both, so a
    non-member costs no extra round trip.
    """
    params = {
        "group_id": group_id,
        "user_id": user_id,
        "settled": settled,
        "cursor": Jsonb(cursor) if cursor is not None else None,
        "limit": HISTORY_PAGE_SIZE,
    }
    with db_service.get_connection() as conn:
        return conn.execute(HISTORY_PAGE_SQL, params).fetchone()
