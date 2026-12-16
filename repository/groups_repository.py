"""Data access for groups and group_members (spec 5, 7.2)."""

from uuid import UUID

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


def list_user_groups(user_id: UUID) -> list[dict]:
    """Groups the user belongs to, newest first, with their member count."""
    with db_service.get_connection() as conn:
        return conn.execute(
            "select g.id, g.name, "
            "(select count(*) from group_members where group_id = g.id) as member_count "
            "from groups g join group_members m on m.group_id = g.id "
            "where m.user_id = %s order by g.created_at desc, g.id",
            (user_id,),
        ).fetchall()


def rename_group(group_id: UUID, name: str) -> dict:
    """Update the group name."""
    raise NotImplementedError  # TODO


def get_member_ids(group_id: UUID) -> set[UUID]:
    """Ids of everyone in the group."""
    with db_service.get_connection() as conn:
        rows = conn.execute(
            "select user_id from group_members where group_id = %s", (group_id,)
        ).fetchall()
    return {row["user_id"] for row in rows}


def get_version(group_id: UUID) -> int:
    """Return groups.version (the overview ETag)."""
    raise NotImplementedError  # TODO


def is_member(group_id: UUID, user_id: UUID) -> bool:
    """Whether the user belongs to the group."""
    with db_service.get_connection() as conn:
        row = conn.execute(
            "select exists (select 1 from group_members "
            "where group_id = %s and user_id = %s) as is_member",
            (group_id, user_id),
        ).fetchone()
    return row["is_member"]
