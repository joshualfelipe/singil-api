"""Balance logic (spec 6)."""

import heapq
from uuid import UUID

from dto.balances_dto import SuggestedPayment


def _largest_first(nets: dict[UUID, int], keep) -> list[tuple[int, str, UUID]]:
    """A heap of (-amount, id, user_id): the biggest amount pops first, ties by id."""
    heap = [
        (-abs(net), str(user_id), user_id) for user_id, net in nets.items() if keep(net)
    ]
    heapq.heapify(heap)
    return heap


def simplify_debts(nets: dict[UUID, int]) -> list[SuggestedPayment]:
    """Match the largest debtor to the largest creditor until everyone is square.

    nets is centavos per member (positive = is owed). Every net balance is kept and
    there are at most n-1 payments.
    """
    creditors = _largest_first(nets, lambda net: net > 0)
    debtors = _largest_first(nets, lambda net: net < 0)
    payments = []
    while creditors and debtors:
        credit, _, creditor = heapq.heappop(creditors)
        debt, _, debtor = heapq.heappop(debtors)
        amount = min(-credit, -debt)
        payments.append(
            SuggestedPayment(from_user=debtor, to_user=creditor, amount_centavos=amount)
        )
        for heap, left, user_id in (
            (creditors, -credit - amount, creditor),
            (debtors, -debt - amount, debtor),
        ):
            if left > 0:
                heapq.heappush(heap, (-left, str(user_id), user_id))
    return payments


def suggested_payments_for(
    user_id: UUID, nets: dict[UUID, int]
) -> list[SuggestedPayment]:
    """Computed over all members, but only the payments the caller pays or receives."""
    return [
        payment
        for payment in simplify_debts(nets)
        if user_id in (payment.from_user, payment.to_user)
    ]
