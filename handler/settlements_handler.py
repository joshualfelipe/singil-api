"""Settlement logic (spec 6, D23)."""

from uuid import UUID


def create_settlement(group_id: UUID, request, user):
    """Validate members and amount, store, log."""
    raise NotImplementedError  # TODO


def settle_all(group_id: UUID, request, user):
    """Recompute the pairwise balance; 409 BALANCE_CHANGED if it differs; 422 if zero."""
    raise NotImplementedError  # TODO


def undo_settlement(settlement_id: UUID, user):
    """Soft delete and log."""
    raise NotImplementedError  # TODO
