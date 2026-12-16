"""Balance queries (spec 6, 7.1)."""

from uuid import UUID

from service import db_service


def get_group_overview(group_id: UUID, user_id: UUID) -> dict:
    """Call the get_group_overview SQL function; it returns the whole screen as jsonb."""
    with db_service.get_connection() as conn:
        row = conn.execute(
            "select get_group_overview(%s, %s) as overview", (group_id, user_id)
        ).fetchone()
    return row["overview"]


def get_net_balances(group_id: UUID) -> dict[UUID, int]:
    """Net centavos per member."""
    raise NotImplementedError  # TODO
