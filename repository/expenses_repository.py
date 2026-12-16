"""Data access for expenses and expense_splits (spec 5, 6)."""

from uuid import UUID

from repository import activity_repository
from service import db_service

EXPENSE_COLUMNS = (
    "id, group_id, description, amount_centavos, paid_by, expense_date, "
    "split_type, note, created_by, created_at, updated_at, deleted_at"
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


# `involved` is the visibility rule (D12): I paid or I have a split row
GET_EXPENSE_SQL = f"""
select {EXPENSE_COLUMNS},
  coalesce((
    select jsonb_agg(jsonb_build_object(
      'user_id', s.user_id, 'share_centavos', s.share_centavos) order by s.user_id)
    from expense_splits s where s.expense_id = e.id), '[]'::jsonb) as splits,
  (e.paid_by = %(user_id)s or exists (
    select 1 from expense_splits s
    where s.expense_id = e.id and s.user_id = %(user_id)s)) as involved
from expenses e where e.id = %(expense_id)s
"""


def get_expense(expense_id: UUID, user_id: UUID) -> dict | None:
    """The expense with its splits and an `involved` flag; None if it does not exist.

    Soft-deleted expenses are returned too (deleted_at is set): restore needs them.
    """
    with db_service.get_connection() as conn:
        return conn.execute(
            GET_EXPENSE_SQL, {"expense_id": expense_id, "user_id": user_id}
        ).fetchone()


def soft_delete(expense_id: UUID) -> None:
    """Set deleted_at."""
    raise NotImplementedError  # TODO


def restore(expense_id: UUID) -> None:
    """Clear deleted_at."""
    raise NotImplementedError  # TODO
