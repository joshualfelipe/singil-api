"""Data access for groups and group_members (spec 5, 7.2)."""

from collections.abc import Callable
from uuid import UUID

from repository import activity_repository
from service import db_service

GROUP_COLUMNS = "id, name, created_by, currency, version, created_at"


def create_group(name: str, currency: str, user_id: UUID) -> dict:
    """Insert the group and its creator as a member in one transaction."""
    with db_service.get_connection() as conn:
        group_id = conn.execute(
            "insert into groups (name, currency, created_by) values (%s, %s, %s) "
            "returning id",
            (name, currency, user_id),
        ).fetchone()["id"]
        conn.execute(
            "insert into group_members (group_id, user_id) values (%s, %s)",
            (group_id, user_id),
        )
        # Read it back: adding the member bumped the version
        return conn.execute(
            f"select {GROUP_COLUMNS} from groups where id = %s", (group_id,)
        ).fetchone()


# One statement: checks the caller is a member, updates, bumps the version (the
# ETag) and returns the old values for the activity log. A null currency keeps it.
UPDATE_GROUP_SQL = f"""
with old as (select name, currency from groups where id = %(group_id)s)
update groups set name = %(name)s, currency = coalesce(%(currency)s, currency),
                  version = version + 1
where id = %(group_id)s and deleted_at is null
  and exists (select 1 from group_members
              where group_id = %(group_id)s and user_id = %(actor_id)s)
returning {GROUP_COLUMNS}, (select name from old) as old_name,
          (select currency from old) as old_currency
"""


def update_group(
    group_id: UUID, name: str, currency: str | None, actor_id: UUID
) -> dict | None:
    """Update the group and log what changed; None if the actor is not a member."""
    params = {
        "group_id": group_id,
        "name": name,
        "currency": currency,
        "actor_id": actor_id,
    }
    with db_service.get_connection() as conn:
        group = conn.execute(UPDATE_GROUP_SQL, params).fetchone()
        if group is None:
            return None
        old_name = group.pop("old_name")
        old_currency = group.pop("old_currency")
        _log_changes(conn, group_id, group, actor_id, old_name, old_currency)
    return group


def _log_changes(
    conn, group_id: UUID, group: dict, actor_id: UUID, old_name: str, old_currency: str
):
    for action, key, old in (
        ("group.renamed", "name", old_name),
        ("group.currency_changed", "currency", old_currency),
    ):
        if group[key] != old:
            activity_repository.log_activity(
                conn,
                group_id,
                actor_id,
                action,
                group_id,
                {key: old},
                {key: group[key]},
            )


def get_member_ids(group_id: UUID) -> set[UUID]:
    """Ids of everyone in the group."""
    with db_service.get_connection() as conn:
        rows = conn.execute(
            "select m.user_id from group_members m join groups g on g.id = m.group_id "
            "where m.group_id = %s and g.deleted_at is null",
            (group_id,),
        ).fetchall()
    return {row["user_id"] for row in rows}


def get_version_if_member(group_id: UUID, user_id: UUID) -> int | None:
    """groups.version (the overview ETag) for a member, None for anyone else.

    One indexed read: the membership check and the version in a single query.
    """
    with db_service.get_connection() as conn:
        row = conn.execute(
            "select g.version from groups g "
            "join group_members m on m.group_id = g.id "
            "where g.id = %s and m.user_id = %s and g.deleted_at is null",
            (group_id, user_id),
        ).fetchone()
    return row["version"] if row else None


def is_member(group_id: UUID, user_id: UUID) -> bool:
    """Whether the user belongs to the group."""
    with db_service.get_connection() as conn:
        row = conn.execute(
            "select exists (select 1 from group_members m "
            "join groups g on g.id = m.group_id "
            "where m.group_id = %s and m.user_id = %s "
            "and g.deleted_at is null) as is_member",
            (group_id, user_id),
        ).fetchone()
    return row["is_member"]


# Who created the group, whether the actor is in it, and whether anyone still has a
# non-zero net (paid - owed + settlements paid - settlements received).
DELETE_FACTS_SQL = """
select
  (select created_by from groups where id = %(group_id)s) as created_by,
  exists (select 1 from group_members m join groups g on g.id = m.group_id
          where m.group_id = %(group_id)s and m.user_id = %(actor_id)s
            and g.deleted_at is null) as actor_is_member,
  exists (
    select 1 from group_members m
    where m.group_id = %(group_id)s and (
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
      ) parts) <> 0
  ) as has_open_balance
"""


# Who owns the group, whether the actor and the chosen person are in it, and their names
# for the activity log.
OWNERSHIP_FACTS_SQL = """
select
  (select created_by from groups where id = %(group_id)s) as created_by,
  exists (select 1 from group_members m join groups g on g.id = m.group_id
          where m.group_id = %(group_id)s and m.user_id = %(actor_id)s
            and g.deleted_at is null) as actor_is_member,
  exists (select 1 from group_members
          where group_id = %(group_id)s and user_id = %(new_owner_id)s) as new_owner_is_member,
  (select name from profiles where id = %(actor_id)s) as actor_name,
  (select name from profiles where id = %(new_owner_id)s) as new_owner_name
"""


def transfer_ownership(
    group_id: UUID, actor_id: UUID, new_owner_id: UUID, check: Callable[[dict], None]
) -> dict:
    """Hand the group to another member if `check(facts)` passes; logs group.owner_changed.

    The group row stays locked until commit, so two transfers can't cross.
    """
    params = {
        "group_id": group_id,
        "actor_id": actor_id,
        "new_owner_id": new_owner_id,
    }
    with db_service.get_connection() as conn:
        conn.execute("select 1 from groups where id = %s for update", (group_id,))
        facts = conn.execute(OWNERSHIP_FACTS_SQL, params).fetchone()
        check(facts)
        group = conn.execute(
            f"update groups set created_by = %s, version = version + 1 "
            f"where id = %s returning {GROUP_COLUMNS}",
            (new_owner_id, group_id),
        ).fetchone()
        activity_repository.log_activity(
            conn,
            group_id,
            actor_id,
            "group.owner_changed",
            new_owner_id,
            {"name": facts["actor_name"]},
            {"name": facts["new_owner_name"]},
        )
    return group


def delete_group(group_id: UUID, actor_id: UUID, check: Callable[[dict], None]) -> None:
    """Soft delete if `check(facts)` passes.

    The group row stays locked until commit, so no expense or payment can slip in
    between the balance check and the delete.
    """
    params = {"group_id": group_id, "actor_id": actor_id}
    with db_service.get_connection() as conn:
        conn.execute("select 1 from groups where id = %s for update", (group_id,))
        check(conn.execute(DELETE_FACTS_SQL, params).fetchone())
        conn.execute("update groups set deleted_at = now() where id = %s", (group_id,))
