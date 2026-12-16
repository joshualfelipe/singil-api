"""Data access for expenses and expense_splits (spec 5, 6)."""

from uuid import UUID


def insert_expense(group_id: UUID, data: dict, shares: dict[UUID, int]) -> dict:
    """Insert expense and splits in one transaction."""
    raise NotImplementedError  # TODO


def update_expense(expense_id: UUID, data: dict, shares: dict[UUID, int]) -> dict:
    """Replace expense and splits in one transaction."""
    raise NotImplementedError  # TODO


def get_expense(expense_id: UUID, user_id: UUID) -> dict | None:
    """Single expense, only if the user is involved (D12)."""
    raise NotImplementedError  # TODO


def soft_delete(expense_id: UUID) -> None:
    """Set deleted_at."""
    raise NotImplementedError  # TODO


def restore(expense_id: UUID) -> None:
    """Clear deleted_at."""
    raise NotImplementedError  # TODO
