"""Admin queries: every group and everything in it, with no per-member filtering."""

from uuid import UUID

from service import db_service

LIST_GROUPS_SQL = """
select g.id, g.name, g.currency, g.created_at, p.name as owner_name,
       (select count(*) from group_members where group_id = g.id) as member_count,
       (select coalesce(sum(amount_centavos), 0) from expenses
         where group_id = g.id and deleted_at is null) as total_spent_centavos
from groups g join profiles p on p.id = g.created_by
where g.deleted_at is null and g.name ilike %(pattern)s
order by g.created_at desc
limit %(limit)s
"""

GROUP_LIMIT = 100


def list_groups(search: str) -> list[dict]:
    """Live groups whose name contains `search`, newest first."""
    escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    params = {"pattern": f"%{escaped}%", "limit": GROUP_LIMIT}
    with db_service.get_connection() as conn:
        return conn.execute(LIST_GROUPS_SQL, params).fetchall()


GROUP_SQL = """
select id, name, created_by, currency, version, created_at
from groups where id = %s and deleted_at is null
"""

# paid - owed + payments sent - payments received: positive means the person is owed
MEMBERS_SQL = """
select p.id as user_id, p.name, p.avatar_url, (
  select coalesce(sum(amount), 0) from (
    select e.amount_centavos as amount from expenses e
     where e.group_id = m.group_id and e.deleted_at is null and e.paid_by = m.user_id
    union all
    select -s.share_centavos from expenses e
      join expense_splits s on s.expense_id = e.id
     where e.group_id = m.group_id and e.deleted_at is null and s.user_id = m.user_id
    union all
    select amount_centavos from settlements
     where group_id = m.group_id and deleted_at is null and from_user = m.user_id
    union all
    select -amount_centavos from settlements
     where group_id = m.group_id and deleted_at is null and to_user = m.user_id
  ) parts) as net_centavos
from group_members m join profiles p on p.id = m.user_id
where m.group_id = %s
order by m.joined_at, p.id
"""

TOTAL_SQL = """
select coalesce(sum(amount_centavos), 0) as total from expenses
where group_id = %s and deleted_at is null
"""

ITEMS_PAGE_SIZE = 20

# Expenses and payments in one list, newest first; offset paging is fine for admins.
ITEMS_SQL = """
select * from (
  select 'expense' as type, e.id, e.description, e.amount_centavos, e.paid_by,
         e.expense_date, e.split_type, e.note, e.created_at, e.updated_at,
         null::uuid as from_user, null::uuid as to_user, null::date as settled_on,
         null::uuid as created_by, e.expense_date as item_date,
         (select coalesce(jsonb_agg(jsonb_build_object(
                   'user_id', s.user_id, 'share_centavos', s.share_centavos)
                 order by s.user_id), '[]'::jsonb)
            from expense_splits s where s.expense_id = e.id) as splits
  from expenses e where e.group_id = %(group_id)s and e.deleted_at is null
  union all
  select 'settlement', t.id, null, t.amount_centavos, null, null, null, null,
         t.created_at, null, t.from_user, t.to_user, t.settled_on, t.created_by,
         t.settled_on, null
  from settlements t where t.group_id = %(group_id)s and t.deleted_at is null
) items
order by item_date desc, created_at desc, id desc
limit %(limit)s offset %(offset)s
"""

FORMER_SQL = """
select id as user_id, name, avatar_url from profiles
where id = any(%s) and id not in (select user_id from group_members where group_id = %s)
order by name
"""


def _referenced_ids(items: list[dict]) -> list[UUID]:
    ids = set()
    for item in items:
        for key in ("paid_by", "from_user", "to_user"):
            if item[key]:
                ids.add(item[key])
        ids.update(UUID(str(split["user_id"])) for split in item["splits"] or [])
    return list(ids)


def get_ledger(group_id: UUID, page: int) -> dict | None:
    """The group, members with nets, one page of every item, and who has left."""
    params = {
        "group_id": group_id,
        "limit": ITEMS_PAGE_SIZE + 1,
        "offset": page * ITEMS_PAGE_SIZE,
    }
    with db_service.get_connection() as conn:
        group = conn.execute(GROUP_SQL, (group_id,)).fetchone()
        if group is None:
            return None
        rows = conn.execute(ITEMS_SQL, params).fetchall()
        items = rows[:ITEMS_PAGE_SIZE]
        return {
            "group": group,
            "members": conn.execute(MEMBERS_SQL, (group_id,)).fetchall(),
            "former_members": conn.execute(
                FORMER_SQL, (_referenced_ids(items), group_id)
            ).fetchall(),
            "total_spent_centavos": conn.execute(TOTAL_SQL, (group_id,)).fetchone()[
                "total"
            ],
            "items": items,
            "has_more": len(rows) > ITEMS_PAGE_SIZE,
        }


def is_group_member(group_id: UUID, user_id: UUID) -> bool:
    with db_service.get_connection() as conn:
        return conn.execute(
            "select exists (select 1 from group_members m join groups g "
            "on g.id = m.group_id where m.group_id = %s and m.user_id = %s "
            "and g.deleted_at is null) as ok",
            (group_id, user_id),
        ).fetchone()["ok"]


ACTIVITY_SQL = """
with visible as (
  select id, action, actor, entity_id, before, after, created_at
  from activity_log
  where group_id = %(group_id)s
    and (%(before_id)s::bigint is null or id < %(before_id)s)
  order by id desc
  limit %(limit)s
)
select coalesce(jsonb_agg(to_jsonb(visible) order by visible.id desc), '[]'::jsonb)
         as items,
       (select coalesce(jsonb_agg(jsonb_build_object(
                 'user_id', p.id, 'name', p.name, 'avatar_url', p.avatar_url)
               order by p.name), '[]'::jsonb)
          from profiles p
         where p.id in (select actor from visible)
           and not exists (select 1 from group_members m
                            where m.group_id = %(group_id)s and m.user_id = p.id)
       ) as former_members
from visible
"""


def list_activity(group_id: UUID, before_id: int | None, limit: int) -> dict:
    """Newest-first audit log entries for the group, with no involvement filter."""
    params = {"group_id": group_id, "before_id": before_id, "limit": limit}
    with db_service.get_connection() as conn:
        return conn.execute(ACTIVITY_SQL, params).fetchone()
