from uuid import uuid4

import pytest

from dto.expenses_dto import Participant
from handler.expenses_handler import convert_split

PAYER, ANA, BEN = uuid4(), uuid4(), uuid4()


def people(*user_ids) -> list[Participant]:
    return [Participant(user_id=user_id) for user_id in user_ids]


def test_equal_split_divides_evenly():
    shares = convert_split("equal", 90_000, people(PAYER, ANA, BEN), PAYER)

    assert shares == {PAYER: 30_000, ANA: 30_000, BEN: 30_000}


def test_equal_split_gives_the_leftover_centavo_to_the_payer():
    shares = convert_split("equal", 10_000, people(ANA, PAYER, BEN), PAYER)

    assert shares == {ANA: 3_333, PAYER: 3_334, BEN: 3_333}


def test_equal_split_gives_two_leftover_centavos_to_the_payer_then_the_next_person():
    shares = convert_split("equal", 10_001, people(ANA, BEN, PAYER), PAYER)

    assert shares == {ANA: 3_334, BEN: 3_333, PAYER: 3_334}


def test_equal_split_without_the_payer_hands_leftovers_out_in_order():
    shares = convert_split("equal", 10_001, people(ANA, BEN), PAYER)

    assert shares == {ANA: 5_001, BEN: 5_000}


def test_equal_split_with_one_person_takes_everything():
    assert convert_split("equal", 12_345, people(ANA), PAYER) == {ANA: 12_345}


def test_equal_split_of_one_centavo_goes_to_the_payer():
    shares = convert_split("equal", 1, people(ANA, PAYER, BEN), PAYER)

    assert shares == {ANA: 0, PAYER: 1, BEN: 0}


@pytest.mark.parametrize("count", range(1, 12))
@pytest.mark.parametrize("total", [1, 99, 100, 10_001, 999_999_999])
def test_equal_shares_always_add_up_to_the_total(total, count):
    members = [uuid4() for _ in range(count)]

    shares = convert_split("equal", total, people(*members), members[-1])

    assert sum(shares.values()) == total
    assert max(shares.values()) - min(shares.values()) <= 1
