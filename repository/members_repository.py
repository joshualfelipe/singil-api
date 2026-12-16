"""Data access for members (spec D3)."""

from uuid import UUID

from repository import activity_repository
from service import db_service

# One statement: checks the actor is a member, finds the profile by email and
# adds it. `on conflict do nothing` makes adding an existing member a no-op.
ADD_MEMBER_SQL = """
with actor as (
  select 1 from group_members
  where group_id = %(group_id)s and user_id = %(actor_id)s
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


def add_member_by_email(group_id: UUID, actor_id: UUID, email: str) -> dict:
    """Add the profile with this email; returns actor_is_member and who was added.

    added_user_id is None when the email has no account or is already a member.
    The member.added activity entry commits with the insert.
    """
    params = {"group_id": group_id, "actor_id": actor_id, "email": email}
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
