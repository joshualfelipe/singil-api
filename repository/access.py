"""SQL shared by the write queries that need to know who may act on a group."""

# True when the group is live and the actor is one of its members or an admin.
# Needs the %(group_id)s, %(actor_id)s and %(is_admin)s parameters.
ACTOR_CAN_ACT_SQL = """exists (
    select 1 from groups ag
    where ag.id = %(group_id)s and ag.deleted_at is null
      and (%(is_admin)s or exists (
        select 1 from group_members am
        where am.group_id = ag.id and am.user_id = %(actor_id)s)))"""
