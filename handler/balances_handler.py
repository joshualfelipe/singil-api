"""Balance logic (spec 6)."""

from uuid import UUID


def simplify_debts(nets: dict[UUID, int]) -> list[tuple[UUID, UUID, int]]:
    """Match largest debtor to largest creditor; at most n-1 payments."""
    raise NotImplementedError  # TODO


def suggested_payments_for(user_id: UUID, nets: dict[UUID, int]) -> list:
    """Only payments where the caller is payer or payee."""
    raise NotImplementedError  # TODO
