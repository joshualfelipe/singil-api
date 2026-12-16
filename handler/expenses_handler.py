"""Expense business logic (spec 6)."""

import math
from decimal import Decimal
from fractions import Fraction
from uuid import UUID

from dto.expenses_dto import Participant, SplitType
from error_handlers import ApiError


def _peso(centavos: int) -> str:
    return f"₱{Decimal(centavos) / 100:,.2f}"


def _payer_first(user_ids: list[UUID], payer_id: UUID) -> list[UUID]:
    """The payer (if taking part) first, then the others in the order given."""
    if payer_id not in user_ids:
        return user_ids
    return [payer_id] + [user_id for user_id in user_ids if user_id != payer_id]


def _check_participants(user_ids: list[UUID]) -> None:
    if not user_ids or len(set(user_ids)) != len(user_ids):
        raise ApiError(
            400, "INVALID_PARTICIPANTS", "Pick each person once, at least one."
        )


def _values_by_user(participants: list[Participant]) -> dict[UUID, Decimal]:
    if any(participant.value is None for participant in participants):
        raise ApiError(400, "SPLIT_VALUE_MISSING", "Every person needs a value.")
    return {participant.user_id: participant.value for participant in participants}


def _equal_shares(total: int, user_ids: list[UUID], payer_id: UUID) -> dict[UUID, int]:
    """total / n each; leftover centavos go one each, payer first."""
    base, leftover = divmod(total, len(user_ids))
    shares = {user_id: base for user_id in user_ids}
    for user_id in _payer_first(user_ids, payer_id)[:leftover]:
        shares[user_id] += 1
    return shares


def _exact_shares(total: int, values: dict[UUID, Decimal]) -> dict[UUID, int]:
    """The amounts as given; they must be whole centavos adding up to the total."""
    if any(v < 0 or v != v.to_integral_value() for v in values.values()):
        raise ApiError(
            400, "INVALID_SPLIT_VALUE", "Amounts must be whole centavos, zero or more."
        )
    shares = {user_id: int(value) for user_id, value in values.items()}
    if sum(shares.values()) != total:
        raise ApiError(
            400, "SPLIT_SUM_MISMATCH", f"The split must add up to {_peso(total)}"
        )
    return shares


def _proportional_shares(
    total: int, weights: dict[UUID, Decimal], payer_id: UUID
) -> dict[UUID, int]:
    """total * weight / sum(weights), rounded down; the leftover goes to the payer."""
    weight_sum = Fraction(sum(weights.values()))
    shares = {
        user_id: math.floor(Fraction(total) * Fraction(weight) / weight_sum)
        for user_id, weight in weights.items()
    }
    leftover = total - sum(shares.values())
    shares[_payer_first(list(shares), payer_id)[0]] += leftover
    return shares


def _percent_shares(
    total: int, values: dict[UUID, Decimal], payer_id: UUID
) -> dict[UUID, int]:
    if any(value < 0 for value in values.values()):
        raise ApiError(400, "INVALID_SPLIT_VALUE", "Percents must be zero or more.")
    if sum(values.values()) != 100:
        raise ApiError(400, "SPLIT_SUM_MISMATCH", "The percents must add up to 100")
    return _proportional_shares(total, values, payer_id)


def _weighted_shares(
    total: int, values: dict[UUID, Decimal], payer_id: UUID
) -> dict[UUID, int]:
    if any(value <= 0 for value in values.values()):
        raise ApiError(400, "INVALID_SPLIT_VALUE", "Shares must be more than zero.")
    return _proportional_shares(total, values, payer_id)


def convert_split(
    split_type: SplitType,
    amount_centavos: int,
    participants: list[Participant],
    payer_id: UUID,
) -> dict[UUID, int]:
    """Turn equal, exact, percent or shares input into exact centavos; remainder goes to the payer."""
    user_ids = [participant.user_id for participant in participants]
    _check_participants(user_ids)
    if split_type == "equal":
        return _equal_shares(amount_centavos, user_ids, payer_id)
    values = _values_by_user(participants)
    if split_type == "exact":
        return _exact_shares(amount_centavos, values)
    if split_type == "percent":
        return _percent_shares(amount_centavos, values, payer_id)
    return _weighted_shares(amount_centavos, values, payer_id)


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
