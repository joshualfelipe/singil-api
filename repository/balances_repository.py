"""Balance queries (spec 6, 7.1)."""

from uuid import UUID


def get_group_overview(group_id: UUID, user_id: UUID) -> dict:
    """Call the get_group_overview SQL function."""
    raise NotImplementedError  # TODO


def get_net_balances(group_id: UUID) -> dict[UUID, int]:
    """Net centavos per member."""
    raise NotImplementedError  # TODO
