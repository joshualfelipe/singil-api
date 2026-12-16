from decimal import Decimal
from uuid import uuid4

import pytest

from dto.expenses_dto import Participant
from error_handlers import ApiError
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


def valued(**values) -> list[Participant]:
    ids = {"ana": ANA, "ben": BEN, "payer": PAYER}
    return [Participant(user_id=ids[name], value=v) for name, v in values.items()]


def test_exact_split_uses_the_amounts_given():
    shares = convert_split(
        "exact", 10_000, valued(ana=7_000, ben=0, payer=3_000), PAYER
    )

    assert shares == {ANA: 7_000, BEN: 0, PAYER: 3_000}


def test_exact_split_must_add_up_to_the_total():
    with pytest.raises(ApiError) as error:
        convert_split("exact", 10_000, valued(ana=7_000, ben=2_000), PAYER)

    assert error.value.code == "SPLIT_SUM_MISMATCH"
    assert error.value.message == "The split must add up to ₱100.00"


@pytest.mark.parametrize("value", [-1, Decimal("10.5")])
def test_exact_split_rejects_negative_or_fractional_centavos(value):
    with pytest.raises(ApiError) as error:
        convert_split("exact", 10_000, valued(ana=value, ben=10_000 - value), PAYER)

    assert error.value.code == "INVALID_SPLIT_VALUE"


def test_percent_split_applies_the_percents():
    shares = convert_split("percent", 10_000, valued(ana=50, ben=25, payer=25), PAYER)

    assert shares == {ANA: 5_000, BEN: 2_500, PAYER: 2_500}


def test_percent_split_gives_the_rounding_leftover_to_the_payer():
    shares = convert_split("percent", 10_001, valued(ana=33, ben=33, payer=34), PAYER)

    assert shares == {ANA: 3_300, BEN: 3_300, PAYER: 3_401}


def test_percent_split_gives_the_leftover_to_the_first_person_without_the_payer():
    shares = convert_split("percent", 10_001, valued(ana=50, ben=50), PAYER)

    assert shares == {ANA: 5_001, BEN: 5_000}


def test_percent_split_must_add_up_to_100():
    with pytest.raises(ApiError) as error:
        convert_split("percent", 10_000, valued(ana=50, ben=49), PAYER)

    assert error.value.code == "SPLIT_SUM_MISMATCH"


def test_shares_split_follows_the_weights():
    shares = convert_split("shares", 10_000, valued(ana=2, ben=1, payer=1), PAYER)

    assert shares == {ANA: 5_000, BEN: 2_500, PAYER: 2_500}


def test_shares_split_gives_the_rounding_leftover_to_the_payer():
    shares = convert_split("shares", 10_000, valued(ana=1, ben=1, payer=1), PAYER)

    assert shares == {ANA: 3_333, BEN: 3_333, PAYER: 3_334}


def test_shares_split_accepts_decimal_weights():
    shares = convert_split(
        "shares", 10_000, valued(ana=Decimal("1.5"), ben=Decimal("0.5")), PAYER
    )

    assert shares == {ANA: 7_500, BEN: 2_500}


@pytest.mark.parametrize("split_type", ["exact", "percent", "shares"])
def test_valued_splits_need_a_value_for_everyone(split_type):
    people_without_value = people(ANA, BEN)

    with pytest.raises(ApiError) as error:
        convert_split(split_type, 10_000, people_without_value, PAYER)

    assert error.value.code == "SPLIT_VALUE_MISSING"


def test_shares_split_rejects_zero_weights():
    with pytest.raises(ApiError) as error:
        convert_split("shares", 10_000, valued(ana=0, ben=1), PAYER)

    assert error.value.code == "INVALID_SPLIT_VALUE"


@pytest.mark.parametrize("split_type", ["equal", "exact", "percent", "shares"])
def test_participants_must_be_unique_and_not_empty(split_type):
    for bad in ([], people(ANA, ANA)):
        with pytest.raises(ApiError) as error:
            convert_split(split_type, 10_000, bad, PAYER)

        assert error.value.code == "INVALID_PARTICIPANTS"


@pytest.mark.parametrize("total", [1, 7, 10_001, 999_999_999])
def test_percent_and_shares_always_add_up_to_the_total(total):
    percent = convert_split(
        "percent",
        total,
        valued(ana=Decimal("33.33"), ben=Decimal("33.33"), payer=Decimal("33.34")),
        PAYER,
    )
    weighted = convert_split(
        "shares", total, valued(ana=3, ben=Decimal("1.7"), payer=5), PAYER
    )

    assert sum(percent.values()) == total
    assert sum(weighted.values()) == total
