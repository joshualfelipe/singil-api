"""Data access for settlements (spec 5, 6)."""

from uuid import UUID


def insert_settlement(
    group_id: UUID,
    from_user: UUID,
    to_user: UUID,
    amount_centavos: int,
    created_by: UUID,
) -> dict:
    """Insert a settlement."""
    raise NotImplementedError  # TODO


def soft_delete(settlement_id: UUID) -> None:
    """Undo a settlement."""
    raise NotImplementedError  # TODO


def get_pairwise_balance(group_id: UUID, user_a: UUID, user_b: UUID) -> int:
    """Positive means user_b owes user_a."""
    raise NotImplementedError  # TODO
