"""Expense business logic (spec 6)."""

import math
from datetime import date
from decimal import Decimal
from fractions import Fraction
from uuid import UUID

from dto.auth_dto import CurrentUser
from dto.expenses_dto import (
    ExpenseRequest,
    ExpenseResponse,
    ExpenseUpdateRequest,
    Participant,
    SplitType,
)
from dto.mutation_dto import MutationResponse
from error_handlers import ApiError
from handler import auth_handler, groups_handler
from repository import expenses_repository
from service import clock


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


def _check_members(involved: set[UUID], member_ids: set[UUID], message: str) -> None:
    if not involved <= member_ids:
        raise ApiError(400, "MEMBER_NOT_IN_GROUP", message)


def _check_everyone_is_a_member(request: ExpenseRequest, member_ids: set[UUID]) -> None:
    involved = {request.paid_by} | {p.user_id for p in request.participants}
    _check_members(
        involved, member_ids, "Everyone on the expense must be a member of the group"
    )


def _check_nobody_has_left(expense: dict, user: CurrentUser) -> None:
    """A restored expense brings its balances back, so everyone on it must still be here."""
    # splits come back from jsonb, so their ids are strings
    split_ids = {UUID(str(split["user_id"])) for split in expense["splits"]}
    involved = {expense["paid_by"]} | split_ids
    member_ids = groups_handler.get_member_ids(expense["group_id"], user)
    _check_members(
        involved,
        member_ids,
        "Someone on this expense has left the group. Add them back before restoring it",
    )


def _expense_fields(request: ExpenseRequest, expense_date: date) -> dict:
    return {
        "description": request.description,
        "amount_centavos": request.amount_centavos,
        "paid_by": request.paid_by,
        "expense_date": expense_date,
        "split_type": request.split_type,
        "note": request.note,
    }


def create_expense(
    group_id: UUID, request: ExpenseRequest, user: CurrentUser
) -> MutationResponse[ExpenseResponse]:
    """Check members, convert the split, store and log it; return the item and the fresh overview."""
    member_ids = groups_handler.get_member_ids(group_id, user)
    _check_everyone_is_a_member(request, member_ids)
    shares = convert_split(
        request.split_type,
        request.amount_centavos,
        request.participants,
        request.paid_by,
    )
    data = _expense_fields(request, request.expense_date or clock.today())
    expense = expenses_repository.insert_expense(
        group_id, {**data, "created_by": user.user_id}, shares
    )
    overview = groups_handler.build_overview(group_id, user.user_id)
    return MutationResponse(item=ExpenseResponse(**expense), overview=overview)


def _load_expense(expense_id: UUID, user: CurrentUser) -> dict:
    """The expense if the caller is involved in it (or is an admin): 404 if missing, 403 if not involved."""
    expense = expenses_repository.get_expense(expense_id, user.user_id)
    if expense is None:
        raise ApiError(404, "NOT_FOUND", "This item no longer exists")
    if not expense["involved"] and not auth_handler.is_admin(user):
        raise ApiError(403, "NOT_INVOLVED", "You're not part of this expense")
    return expense


def _load_live_expense(expense_id: UUID, user: CurrentUser) -> dict:
    """Like _load_expense, but a soft-deleted expense counts as missing."""
    expense = _load_expense(expense_id, user)
    if expense["deleted_at"] is not None:
        raise ApiError(404, "NOT_FOUND", "This item no longer exists")
    return expense


def get_expense(expense_id: UUID, user: CurrentUser) -> ExpenseResponse:
    """One expense with its splits, only for people involved in it (D12)."""
    return ExpenseResponse(**_load_live_expense(expense_id, user))


def _stale_edit() -> ApiError:
    return ApiError(
        409, "CONFLICT", "Someone just changed this. Reload to see the latest"
    )


def update_expense(
    expense_id: UUID, request: ExpenseUpdateRequest, user: CurrentUser
) -> MutationResponse[ExpenseResponse]:
    """Replace the expense if the editor saw its latest version (else 409 CONFLICT)."""
    expense = _load_live_expense(expense_id, user)
    if request.expected_updated_at != expense["updated_at"]:
        raise _stale_edit()
    member_ids = groups_handler.get_member_ids(expense["group_id"], user)
    _check_everyone_is_a_member(request, member_ids)
    shares = convert_split(
        request.split_type,
        request.amount_centavos,
        request.participants,
        request.paid_by,
    )
    data = _expense_fields(request, request.expense_date or expense["expense_date"])
    updated = expenses_repository.update_expense(
        expense_id, request.expected_updated_at, data, shares, user.user_id, expense
    )
    if updated is None:
        raise _stale_edit()
    overview = groups_handler.build_overview(expense["group_id"], user.user_id)
    return MutationResponse(item=ExpenseResponse(**updated), overview=overview)


def _mutation(expense: dict, splits: list[dict], user: CurrentUser):
    """The changed expense plus the fresh overview (nothing for the screen to refetch)."""
    overview = groups_handler.build_overview(expense["group_id"], user.user_id)
    return MutationResponse(
        item=ExpenseResponse(**expense, splits=splits), overview=overview
    )


def delete_expense(
    expense_id: UUID, user: CurrentUser
) -> MutationResponse[ExpenseResponse]:
    """Soft delete (balances ignore it, History shows it deleted) and log it."""
    expense = _load_live_expense(expense_id, user)
    deleted = expenses_repository.soft_delete(expense_id, user.user_id, expense)
    if deleted is None:  # someone deleted it a moment ago
        raise ApiError(404, "NOT_FOUND", "This item no longer exists")
    return _mutation(deleted, expense["splits"], user)


def restore_expense(
    expense_id: UUID, user: CurrentUser
) -> MutationResponse[ExpenseResponse]:
    """Undo a soft delete (the Undo toast)."""
    expense = _load_expense(expense_id, user)
    if expense["deleted_at"] is None:
        raise ApiError(409, "NOT_DELETED", "This expense is not deleted")
    _check_nobody_has_left(expense, user)
    restored = expenses_repository.restore(expense_id, user.user_id, expense)
    if restored is None:  # someone restored it a moment ago
        raise ApiError(409, "NOT_DELETED", "This expense is not deleted")
    return _mutation(restored, expense["splits"], user)
