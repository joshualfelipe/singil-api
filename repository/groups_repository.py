"""Data access for groups and group_members (spec 5, 7.2)."""

from uuid import UUID

from repository import activity_repository
from service import db_service

GROUP_COLUMNS = "id, name, created_by, version, created_at"


def create_group(name: str, user_id: UUID) -> dict:
    """Insert the group and its creator as a member in one transaction."""
    with db_service.get_connection() as conn:
        group_id = conn.execute(
            "insert into groups (name, created_by) values (%s, %s) returning id",
            (name, user_id),
        ).fetchone()["id"]
        conn.execute(
            "insert into group_members (group_id, user_id) values (%s, %s)",
            (group_id, user_id),
        )
        # Read it back: adding the member bumped the version
        return conn.execute(
            f"select {GROUP_COLUMNS} from groups where id = %s", (group_id,)
        ).fetchone()


# One statement: checks the caller is a member, renames, bumps the version (the
# ETag) and returns the old name for the activity log.
RENAME_GROUP_SQL = f"""
with old as (select name from groups where id = %(group_id)s)
update groups set name = %(name)s, version = version + 1
where id = %(group_id)s
  and exists (select 1 from group_members
              where group_id = %(group_id)s and user_id = %(actor_id)s)
returning {GROUP_COLUMNS}, (select name from old) as old_name
"""


def rename_group(group_id: UUID, name: str, actor_id: UUID) -> dict | None:
    """Rename and log group.renamed; None if the actor is not a member."""
    params = {"group_id": group_id, "name": name, "actor_id": actor_id}
    with db_service.get_connection() as conn:
        group = conn.execute(RENAME_GROUP_SQL, params).fetchone()
        if group is None:
            return None
        old_name = group.pop("old_name")
        activity_repository.log_activity(
            conn,
            group_id,
            actor_id,
            "group.renamed",
            group_id,
            {"name": old_name},
            {"name": name},
        )
    return group


def get_member_ids(group_id: UUID) -> set[UUID]:
    """Ids of everyone in the group."""
    with db_service.get_connection() as conn:
        rows = conn.execute(
            "select user_id from group_members where group_id = %s", (group_id,)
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
            "where g.id = %s and m.user_id = %s",
            (group_id, user_id),
        ).fetchone()
    return row["version"] if row else None


def is_member(group_id: UUID, user_id: UUID) -> bool:
    """Whether the user belongs to the group."""
    with db_service.get_connection() as conn:
        row = conn.execute(
            "select exists (select 1 from group_members "
            "where group_id = %s and user_id = %s) as is_member",
            (group_id, user_id),
        ).fetchone()
    return row["is_member"]
