"""Expense business logic (spec 6)."""

from uuid import UUID

from dto.expenses_dto import Participant, SplitType


def _payer_first(user_ids: list[UUID], payer_id: UUID) -> list[UUID]:
    """The payer (if taking part) first, then the others in the order given."""
    if payer_id not in user_ids:
        return user_ids
    return [payer_id] + [user_id for user_id in user_ids if user_id != payer_id]


def _equal_shares(total: int, user_ids: list[UUID], payer_id: UUID) -> dict[UUID, int]:
    """total / n each; leftover centavos go one each, payer first."""
    base, leftover = divmod(total, len(user_ids))
    shares = {user_id: base for user_id in user_ids}
    for user_id in _payer_first(user_ids, payer_id)[:leftover]:
        shares[user_id] += 1
    return shares


def convert_split(
    split_type: SplitType,
    amount_centavos: int,
    participants: list[Participant],
    payer_id: UUID,
) -> dict[UUID, int]:
    """Turn equal, exact, percent or shares input into exact centavos; remainder goes to the payer."""
    user_ids = [participant.user_id for participant in participants]
    if split_type == "equal":
        return _equal_shares(amount_centavos, user_ids, payer_id)
    raise NotImplementedError  # TODO: exact, percent and shares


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
