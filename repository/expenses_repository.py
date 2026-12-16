"""Data access for expenses and expense_splits (spec 5, 6)."""

from datetime import datetime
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


UPDATE_EXPENSE_SQL = f"""
update expenses set description = %(description)s,
  amount_centavos = %(amount_centavos)s, paid_by = %(paid_by)s,
  expense_date = %(expense_date)s, split_type = %(split_type)s,
  note = %(note)s, updated_at = now()
where id = %(expense_id)s and updated_at = %(expected_updated_at)s
  and deleted_at is null
returning {EXPENSE_COLUMNS}
"""


def _snapshot(expense: dict) -> dict:
    """An expense as stored in the activity log (without the visibility flag)."""
    return {key: value for key, value in expense.items() if key != "involved"}


def update_expense(
    expense_id: UUID,
    expected_updated_at: datetime,
    data: dict,
    shares: dict[UUID, int],
    actor_id: UUID,
    before: dict,
) -> dict | None:
    """Replace the expense and its splits and log it in one transaction.

    Returns None, changing nothing, if updated_at is no longer expected_updated_at
    (someone edited or deleted it first).
    """
    params = {
        **data,
        "expense_id": expense_id,
        "expected_updated_at": expected_updated_at,
    }
    with db_service.get_connection() as conn:
        expense = conn.execute(UPDATE_EXPENSE_SQL, params).fetchone()
        if expense is None:
            return None
        conn.execute("delete from expense_splits where expense_id = %s", (expense_id,))
        _write_splits(conn, expense_id, shares)
        updated = {**expense, "splits": _split_rows(shares)}
        activity_repository.log_activity(
            conn,
            expense["group_id"],
            actor_id,
            "expense.updated",
            expense_id,
            _snapshot(before),
            updated,
        )
    return updated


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


SOFT_DELETE_SQL = f"""
update expenses set deleted_at = now()
where id = %s and deleted_at is null returning {EXPENSE_COLUMNS}
"""

RESTORE_SQL = f"""
update expenses set deleted_at = null
where id = %s and deleted_at is not null returning {EXPENSE_COLUMNS}
"""


def _set_deleted(sql: str, action: str, expense_id: UUID, actor_id: UUID, before: dict):
    """Run the delete or restore statement and log it; None if it changed nothing."""
    with db_service.get_connection() as conn:
        expense = conn.execute(sql, (expense_id,)).fetchone()
        if expense is None:
            return None
        activity_repository.log_activity(
            conn,
            expense["group_id"],
            actor_id,
            action,
            expense_id,
            _snapshot(before),
            {**expense, "splits": before["splits"]},
        )
    return expense


def soft_delete(expense_id: UUID, actor_id: UUID, before: dict) -> dict | None:
    """Set deleted_at and log expense.deleted; None if it was already deleted."""
    return _set_deleted(
        SOFT_DELETE_SQL, "expense.deleted", expense_id, actor_id, before
    )


def restore(expense_id: UUID, actor_id: UUID, before: dict) -> dict | None:
    """Clear deleted_at and log expense.restored; None if it was not deleted."""
    return _set_deleted(RESTORE_SQL, "expense.restored", expense_id, actor_id, before)
