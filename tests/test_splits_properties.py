from decimal import Decimal
from uuid import uuid4

from hypothesis import given
from hypothesis import strategies as st

from dto.expenses_dto import Participant
from handler.expenses_handler import convert_split

totals = st.integers(min_value=1, max_value=10**9)
headcounts = st.integers(min_value=1, max_value=12)


def make_people(count, values=None):
    ids = [uuid4() for _ in range(count)]
    values = values or [None] * count
    return ids, [Participant(user_id=i, value=v) for i, v in zip(ids, values)]


@given(totals, headcounts, st.data())
def test_equal_split_adds_up_and_differs_by_at_most_one_centavo(total, count, data):
    ids, people = make_people(count)
    payer = data.draw(st.sampled_from(ids))

    shares = convert_split("equal", total, people, payer)

    assert sum(shares.values()) == total
    assert max(shares.values()) - min(shares.values()) <= 1


@given(
    totals, st.lists(st.integers(min_value=1, max_value=1000), min_size=1, max_size=12)
)
def test_shares_split_adds_up_and_is_never_negative(total, weights):
    ids, people = make_people(len(weights), [Decimal(w) for w in weights])

    shares = convert_split("shares", total, people, ids[0])

    assert sum(shares.values()) == total
    assert all(share >= 0 for share in shares.values())


@given(totals, st.integers(min_value=1, max_value=12), st.data())
def test_percent_split_adds_up(total, count, data):
    cuts = sorted(
        data.draw(st.lists(st.integers(0, 100), min_size=count - 1, max_size=count - 1))
    )
    percents = [b - a for a, b in zip([0, *cuts], [*cuts, 100])]
    ids, people = make_people(count, [Decimal(p) for p in percents])

    shares = convert_split("percent", total, people, ids[0])

    assert sum(shares.values()) == total
    assert all(share >= 0 for share in shares.values())
