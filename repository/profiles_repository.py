"""Data access for profiles (spec 5).

Each function is one SQL statement, so one round trip to the database: every
round trip to Supabase costs ~0.4 s from the Philippines.
"""

from uuid import UUID

from service import db_service

PROFILE_COLUMNS = "id, name, email, avatar_url, created_at"

# Insert the profile if it is missing, then return it. A data-modifying CTE does
# not show its row to later reads of the table, so `created` is unioned in.
GET_OR_CREATE_CTES = f"""
created as (
  insert into profiles (id, name, email, avatar_url)
  values (%(id)s, %(name)s, %(email)s, %(avatar_url)s)
  on conflict (id) do nothing
  returning {PROFILE_COLUMNS}
),
profile as (
  select {PROFILE_COLUMNS} from created
  union all
  select {PROFILE_COLUMNS} from profiles
  where id = %(id)s and not exists (select 1 from created)
)
"""

GET_OR_CREATE_SQL = f"with {GET_OR_CREATE_CTES} select * from profile"

# My net in a group: paid - owed + settlements I paid - settlements I received
# (the same as the sum of my pairwise balances in the overview). Positive = I am owed.
MY_NET_SQL = """
select coalesce(sum(amount), 0) from (
  select e.amount_centavos as amount from expenses e
  where e.group_id = g.id and e.deleted_at is null and e.paid_by = %(id)s
  union all
  select -s.share_centavos from expenses e
  join expense_splits s on s.expense_id = e.id
  where e.group_id = g.id and e.deleted_at is null and s.user_id = %(id)s
  union all
  select amount_centavos from settlements
  where group_id = g.id and deleted_at is null and from_user = %(id)s
  union all
  select -amount_centavos from settlements
  where group_id = g.id and deleted_at is null and to_user = %(id)s
) parts
"""

# Whether everyone in the group is at zero (and something was ever recorded) and when
# the group last changed; a fully settled group hides itself 24 hours after that.
SETTLED_SQL = """
select not exists (
  select 1 from group_members gm
  where gm.group_id = g.id and (
    select coalesce(sum(amount), 0) from (
      select e.amount_centavos as amount from expenses e
       where e.group_id = g.id and e.deleted_at is null and e.paid_by = gm.user_id
      union all
      select -s.share_centavos from expenses e
        join expense_splits s on s.expense_id = e.id
       where e.group_id = g.id and e.deleted_at is null and s.user_id = gm.user_id
      union all
      select amount_centavos from settlements
       where group_id = g.id and deleted_at is null and from_user = gm.user_id
      union all
      select -amount_centavos from settlements
       where group_id = g.id and deleted_at is null and to_user = gm.user_id
    ) parts) <> 0
) and (
  exists (select 1 from expenses where group_id = g.id and deleted_at is null)
  or exists (select 1 from settlements where group_id = g.id and deleted_at is null)
)
"""

LAST_ACTIVITY_SQL = "(select max(created_at) from activity_log where group_id = g.id)"

# Hidden by choice until the group has new activity, or settled for 24 hours (unless I
# showed it after its last activity). New activity brings a hidden group back.
HIDDEN_SQL = f"""
case
  when v.hidden and coalesce({LAST_ACTIVITY_SQL} <= v.changed_at, true) then true
  else coalesce(({SETTLED_SQL}) and {LAST_ACTIVITY_SQL} < now() - interval '24 hours'
                and (v.changed_at is null or {LAST_ACTIVITY_SQL} > v.changed_at), false)
end
"""

# The same, plus the groups I belong to (newest first) as a json list
GET_ME_SQL = f"""
with {GET_OR_CREATE_CTES}
select profile.*, (
  select coalesce(jsonb_agg(jsonb_build_object(
    'id', g.id,
    'name', g.name,
    'created_by', g.created_by,
    'currency', g.currency,
    'member_count', (select count(*) from group_members where group_id = g.id),
    'my_net_centavos', ({MY_NET_SQL}),
    'hidden', ({HIDDEN_SQL})
  ) order by g.created_at desc, g.id), '[]'::jsonb)
  from groups g join group_members m on m.group_id = g.id
  left join group_visibility v on v.group_id = g.id and v.user_id = m.user_id
  where m.user_id = %(id)s and g.deleted_at is null
) as groups
from profile
"""


def _run(sql: str, user_id: UUID, name: str, email: str, avatar_url: str | None):
    params = {"id": user_id, "name": name, "email": email, "avatar_url": avatar_url}
    with db_service.get_connection() as conn:
        return conn.execute(sql, params).fetchone()


def get_or_create_profile(
    user_id: UUID, name: str, email: str, avatar_url: str | None
) -> dict:
    """The profile row, created from the token claims on first sign-in."""
    return _run(GET_OR_CREATE_SQL, user_id, name, email, avatar_url)


def get_me(user_id: UUID, name: str, email: str, avatar_url: str | None) -> dict:
    """The profile row (created if missing) with a `groups` list, in one query."""
    return _run(GET_ME_SQL, user_id, name, email, avatar_url)


def get_names(user_ids: list[UUID]) -> list[dict]:
    """user_id, name and avatar_url of these profiles; one statement."""
    with db_service.get_connection() as conn:
        return conn.execute(
            "select id as user_id, name, avatar_url from profiles "
            "where id = any(%s) order by name",
            (user_ids,),
        ).fetchall()


def update_name(user_id: UUID, name: str) -> dict | None:
    """Set the display name; one statement. None if the profile is missing.

    Bumps the version of the user's groups too, so their overview ETag changes and
    other members' screens pick up the new name instead of getting a 304.
    """
    with db_service.get_connection() as conn:
        return conn.execute(
            f"""
            with renamed as (
              update profiles set name = %(name)s where id = %(user_id)s
              returning {PROFILE_COLUMNS}
            ), bumped as (
              update groups set version = version + 1
              where id in (select group_id from group_members where user_id = %(user_id)s)
            )
            select * from renamed
            """,
            {"name": name, "user_id": user_id},
        ).fetchone()


def set_hidden(group_id: UUID, user_id: UUID, hidden: bool) -> bool:
    """Hide or unhide a group for this member; False if they are not in the group."""
    with db_service.get_connection() as conn:
        row = conn.execute(
            """
            insert into group_visibility (group_id, user_id, hidden)
            select m.group_id, m.user_id, %(hidden)s
            from group_members m join groups g on g.id = m.group_id
            where m.group_id = %(group_id)s and m.user_id = %(user_id)s
              and g.deleted_at is null
            on conflict (group_id, user_id)
            do update set hidden = excluded.hidden, changed_at = now()
            returning hidden
            """,
            {"group_id": group_id, "user_id": user_id, "hidden": hidden},
        ).fetchone()
    return row is not None


def get_ids_by_email(user_ids: list[UUID], emails: list[str]) -> set[UUID]:
    """Which of these profiles have one of these (lowercase) emails."""
    with db_service.get_connection() as conn:
        rows = conn.execute(
            "select id from profiles where id = any(%s) and lower(email) = any(%s)",
            (user_ids, emails),
        ).fetchall()
    return {row["id"] for row in rows}
