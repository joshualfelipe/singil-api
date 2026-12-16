"""Expense business logic (spec 6)."""

from uuid import UUID


def convert_split(
    split_type: str, amount_centavos: int, participants: list, payer_id: UUID
) -> dict[UUID, int]:
    """Turn equal, exact, percent or shares input into exact centavos; remainder goes to the payer."""
    raise NotImplementedError  # TODO


def create_expense(group_id: UUID, request, user):
    """Validate members and split sum, store, log activity."""
    raise NotImplementedError  # TODO


def update_expense(expense_id: UUID, request, user):
    """Check expected_updated_at (409 CONFLICT), replace, log before/after."""
    raise NotImplementedError  # TODO


def delete_expense(expense_id: UUID, user):
    """Soft delete and log."""
    raise NotImplementedError  # TODO


def restore_expense(expense_id: UUID, user):
    """Undo a soft delete."""
    raise NotImplementedError  # TODO
