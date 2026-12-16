"""Data access for group invite links."""

import secrets
from uuid import UUID

from repository import activity_repository
from service import db_service

NEW_TOKEN_BYTES = 24
LINK_LIFETIME = "1 day"

PREVIEW_SQL = """
select g.id, g.name,
       (select count(*) from group_members where group_id = g.id) as member_count,
       exists (select 1 from group_members
               where group_id = g.id and user_id = %(user_id)s) as already_member
from groups g
where g.invite_token = %(token)s and g.invite_expires_at > now()
  and g.deleted_at is null
"""

JOIN_SQL = """
insert into group_members (group_id, user_id)
select %(group_id)s, id from profiles where id = %(user_id)s
on conflict do nothing
returning user_id
"""


def _new_token() -> str:
    return secrets.token_urlsafe(NEW_TOKEN_BYTES)


def get_creator_and_token(group_id: UUID) -> dict | None:
    """created_by and invite_token of a live group, or None."""
    with db_service.get_connection() as conn:
        return conn.execute(
            "select created_by, invite_token from groups "
            "where id = %s and deleted_at is null",
            (group_id,),
        ).fetchone()


def set_token(group_id: UUID, replace: bool) -> str:
    """Make a link token that lasts a day; returns the current one.

    With replace=False a token that is still valid is kept.
    """
    keep_unless = (
        ""
        if replace
        else (
            "and (invite_token is null or invite_expires_at is null "
            "or invite_expires_at <= now())"
        )
    )
    with db_service.get_connection() as conn:
        conn.execute(
            f"update groups set invite_token = %s, "
            f"invite_expires_at = now() + interval '{LINK_LIFETIME}' "
            f"where id = %s {keep_unless}",
            (_new_token(), group_id),
        )
        return conn.execute(
            "select invite_token from groups where id = %s", (group_id,)
        ).fetchone()["invite_token"]


def preview(token: str, user_id: UUID) -> dict | None:
    with db_service.get_connection() as conn:
        return conn.execute(
            PREVIEW_SQL, {"token": token, "user_id": user_id}
        ).fetchone()


def join(token: str, user_id: UUID) -> UUID | None:
    """Add the user to the group behind the token; None for an unknown token.

    Joining twice is a no-op. A new member is logged as member.added and
    the group_members trigger bumps the group version.
    """
    with db_service.get_connection() as conn:
        group = conn.execute(
            "select id from groups where invite_token = %s "
            "and invite_expires_at > now() and deleted_at is null",
            (token,),
        ).fetchone()
        if group is None:
            return None
        params = {"group_id": group["id"], "user_id": user_id}
        added = conn.execute(JOIN_SQL, params).fetchone()
        if added is not None:
            name = conn.execute(
                "select name from profiles where id = %s", (user_id,)
            ).fetchone()["name"]
            activity_repository.log_activity(
                conn,
                group["id"],
                user_id,
                "member.added",
                user_id,
                None,
                {"user_id": user_id, "name": name},
            )
        return group["id"]
