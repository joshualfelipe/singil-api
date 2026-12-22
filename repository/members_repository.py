"""Data access for members (spec D3)."""

from typing import Callable
from uuid import UUID

from repository import activity_repository
from repository.access import ACTOR_CAN_ACT_SQL
from service import db_service

# One statement: checks the actor is a member, finds the profile by email and
# adds it. `on conflict do nothing` makes adding an existing member a no-op.
ADD_MEMBER_SQL = f"""
with actor as (
  select 1 where {ACTOR_CAN_ACT_SQL}
),
target as (
  select id, name from profiles
  where lower(email) = %(email)s and exists (select 1 from actor)
),
added as (
  insert into group_members (group_id, user_id)
  select %(group_id)s, id from target
  on conflict do nothing
  returning user_id
)
select exists (select 1 from actor) as actor_is_member,
       (select user_id from added) as added_user_id,
       (select name from target) as added_name
"""


def add_member_by_email(
    group_id: UUID, actor_id: UUID, email: str, is_admin: bool = False
) -> dict:
    """Add the profile with this email; returns actor_is_member and who was added.

    added_user_id is None when the email has no account or is already a member.
    The member.added activity entry commits with the insert.
    """
    params = {
        "group_id": group_id,
        "actor_id": actor_id,
        "email": email,
        "is_admin": is_admin,
    }
    with db_service.get_connection() as conn:
        result = conn.execute(ADD_MEMBER_SQL, params).fetchone()
        if result["added_user_id"] is not None:
            activity_repository.log_activity(
                conn,
                group_id,
                actor_id,
                "member.added",
                result["added_user_id"],
                None,
                {"user_id": result["added_user_id"], "name": result["added_name"]},
            )
    return result


LOCK_GROUP_SQL = "select 1 from groups where id = %s for update"

# Who is who, plus the target's net over non-deleted rows (paid - owed + settlements
# paid - settlements received); removal is only allowed when it is exactly 0.
REMOVAL_FACTS_SQL = f"""
select
  (select created_by from groups where id = %(group_id)s) as created_by,
  {ACTOR_CAN_ACT_SQL} as actor_is_member,
  (select p.name from group_members m join profiles p on p.id = m.user_id
   where m.group_id = %(group_id)s and m.user_id = %(target_id)s) as target_name,
  (select coalesce(sum(amount), 0) from (
     select e.amount_centavos as amount from expenses e
      where e.group_id = %(group_id)s and e.deleted_at is null
        and e.paid_by = %(target_id)s
     union all
     select -s.share_centavos from expenses e
       join expense_splits s on s.expense_id = e.id
      where e.group_id = %(group_id)s and e.deleted_at is null
        and s.user_id = %(target_id)s
     union all
     select amount_centavos from settlements
      where group_id = %(group_id)s and deleted_at is null
        and from_user = %(target_id)s
     union all
     select -amount_centavos from settlements
      where group_id = %(group_id)s and deleted_at is null
        and to_user = %(target_id)s) parts) as net_centavos
"""


def _delete_membership(
    group_id: UUID,
    actor_id: UUID,
    target_id: UUID,
    check: Callable[[dict], None],
    action: str,
    is_admin: bool = False,
) -> dict:
    """Delete the membership if `check(facts)` passes; returns the facts.

    `check` gets created_by, actor_is_member, target_name (None when the target is
    not a member) and net_centavos, and raises to abort before anything changes.
    The group row stays locked until commit, so a concurrent change to the group
    cannot slip in between the balance check and the delete. The `action` activity
    entry (member.removed or member.left) commits with the delete.
    """
    params = {
        "group_id": group_id,
        "actor_id": actor_id,
        "target_id": target_id,
        "is_admin": is_admin,
    }
    with db_service.get_connection() as conn:
        conn.execute(LOCK_GROUP_SQL, (group_id,))
        facts = conn.execute(REMOVAL_FACTS_SQL, params).fetchone()
        check(facts)
        conn.execute(
            "delete from group_members where group_id = %s and user_id = %s",
            (group_id, target_id),
        )
        activity_repository.log_activity(
            conn,
            group_id,
            actor_id,
            action,
            target_id,
            {"user_id": target_id, "name": facts["target_name"]},
            None,
        )
    return facts


def remove_member(
    group_id: UUID,
    actor_id: UUID,
    target_id: UUID,
    check: Callable[[dict], None],
    is_admin: bool = False,
) -> dict:
    """The creator or an admin removes someone (logged as member.removed)."""
    return _delete_membership(
        group_id, actor_id, target_id, check, "member.removed", is_admin
    )


def leave_group(group_id: UUID, user_id: UUID, check: Callable[[dict], None]) -> dict:
    """A member leaves (logged as member.left); same checks and locking as removal."""
    return _delete_membership(group_id, user_id, user_id, check, "member.left")
