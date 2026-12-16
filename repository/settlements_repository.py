"""Data access for settlements (spec 5, 6)."""

from uuid import UUID

from repository import activity_repository
from service import db_service

SETTLEMENT_COLUMNS = (
    "id, group_id, from_user, to_user, amount_centavos, settled_on, "
    "created_by, created_at, deleted_at"
)


def insert_settlement(group_id: UUID, data: dict) -> dict:
    """Insert the settlement and log settlement.created in one transaction."""
    with db_service.get_connection() as conn:
        settlement = conn.execute(
            "insert into settlements (group_id, from_user, to_user, amount_centavos, "
            "settled_on, created_by) values (%(group_id)s, %(from_user)s, "
            "%(to_user)s, %(amount_centavos)s, %(settled_on)s, %(created_by)s) "
            f"returning {SETTLEMENT_COLUMNS}",
            {**data, "group_id": group_id},
        ).fetchone()
        activity_repository.log_activity(
            conn,
            group_id,
            data["created_by"],
            "settlement.created",
            settlement["id"],
            None,
            settlement,
        )
    return settlement


def get_settlement(settlement_id: UUID) -> dict | None:
    """The settlement (deleted ones too, with deleted_at set), None if missing."""
    with db_service.get_connection() as conn:
        return conn.execute(
            f"select {SETTLEMENT_COLUMNS} from settlements where id = %s",
            (settlement_id,),
        ).fetchone()


def soft_delete(settlement_id: UUID, actor_id: UUID, before: dict) -> dict | None:
    """Undo: set deleted_at and log settlement.deleted; None if already undone."""
    with db_service.get_connection() as conn:
        settlement = conn.execute(
            "update settlements set deleted_at = now() "
            f"where id = %s and deleted_at is null returning {SETTLEMENT_COLUMNS}",
            (settlement_id,),
        ).fetchone()
        if settlement is None:
            return None
        activity_repository.log_activity(
            conn,
            settlement["group_id"],
            actor_id,
            "settlement.deleted",
            settlement_id,
            before,
            settlement,
        )
    return settlement
