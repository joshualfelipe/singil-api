from uuid import uuid4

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
