import random
from uuid import UUID

from handler.balances_handler import simplify_debts, suggested_payments_for

ANA, BEN, CAL, DEE = (UUID(int=i) for i in range(1, 5))


def apply(nets: dict[UUID, int], payments) -> dict[UUID, int]:
    """The net balances after everyone makes the suggested payments."""
    after = dict(nets)
    for payment in payments:
        after[payment.from_user] += payment.amount_centavos
        after[payment.to_user] -= payment.amount_centavos
    return after


def test_one_debtor_pays_one_creditor():
    payments = simplify_debts({ANA: 5_000, BEN: -5_000})

    assert [(p.from_user, p.to_user, p.amount_centavos) for p in payments] == [
        (BEN, ANA, 5_000)
    ]


def test_everyone_square_means_no_payments():
    assert simplify_debts({ANA: 0, BEN: 0}) == []


def test_largest_debtor_pays_largest_creditor_first():
    nets = {ANA: 7_000, BEN: 3_000, CAL: -6_000, DEE: -4_000}

    payments = simplify_debts(nets)

    assert (payments[0].from_user, payments[0].to_user) == (CAL, ANA)
    assert payments[0].amount_centavos == 6_000


def test_a_chain_of_debts_collapses():
    # Ben owes Ana 100 and Cal owes Ben 100: Cal can pay Ana directly
    payments = simplify_debts({ANA: 10_000, BEN: 0, CAL: -10_000})

    assert [(p.from_user, p.to_user) for p in payments] == [(CAL, ANA)]


def test_suggested_payments_only_include_the_callers():
    nets = {ANA: 7_000, BEN: 3_000, CAL: -6_000, DEE: -4_000}

    payments = suggested_payments_for(BEN, nets)

    assert all(BEN in (p.from_user, p.to_user) for p in payments)
    assert payments


def test_random_groups_end_square_with_at_most_n_minus_1_payments():
    rng = random.Random(7)
    for _ in range(200):
        size = rng.randint(2, 8)
        users = [UUID(int=i + 1) for i in range(size)]
        amounts = [rng.randint(-50_000, 50_000) for _ in users[:-1]]
        nets = dict(zip(users, amounts + [-sum(amounts)]))

        payments = simplify_debts(nets)

        assert len(payments) <= size - 1
        assert all(p.amount_centavos > 0 for p in payments)
        assert set(apply(nets, payments).values()) <= {0}
