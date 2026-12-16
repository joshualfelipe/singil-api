"""Data access for expenses and expense_splits (spec 5, 6)."""

from uuid import UUID

from repository import activity_repository
from service import db_service

EXPENSE_COLUMNS = (
    "id, group_id, description, amount_centavos, paid_by, expense_date, "
    "split_type, note, created_by, created_at, updated_at"
)


def _split_rows(shares: dict[UUID, int]) -> list[dict]:
    return [{"user_id": user_id, "share_centavos": s} for user_id, s in shares.items()]


def _write_splits(conn, expense_id: UUID, shares: dict[UUID, int]) -> None:
    with conn.cursor() as cursor:
        cursor.executemany(
            "insert into expense_splits (expense_id, user_id, share_centavos) "
            "values (%s, %s, %s)",
            [(expense_id, user_id, share) for user_id, share in shares.items()],
        )


def insert_expense(group_id: UUID, data: dict, shares: dict[UUID, int]) -> dict:
    """Insert expense and splits and log it, all in one transaction."""
    with db_service.get_connection() as conn:
        expense = conn.execute(
            "insert into expenses (group_id, description, amount_centavos, paid_by, "
            "expense_date, split_type, note, created_by) values (%(group_id)s, "
            "%(description)s, %(amount_centavos)s, %(paid_by)s, %(expense_date)s, "
            "%(split_type)s, %(note)s, %(created_by)s) "
            f"returning {EXPENSE_COLUMNS}",
            {**data, "group_id": group_id},
        ).fetchone()
        _write_splits(conn, expense["id"], shares)
        created = {**expense, "splits": _split_rows(shares)}
        activity_repository.log_activity(
            conn,
            group_id,
            data["created_by"],
            "expense.created",
            expense["id"],
            None,
            created,
        )
    return created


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
