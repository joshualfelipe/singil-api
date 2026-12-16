import pytest
from pydantic import BaseModel

from error_handlers import ApiError
from handler.cursor import decode_cursor, encode_cursor


class Keyset(BaseModel):
    id: int


def test_a_cursor_round_trips():
    assert decode_cursor(encode_cursor({"id": 7}), Keyset) == Keyset(id=7)


def test_no_cursor_means_the_first_or_last_page():
    assert encode_cursor(None) is None
    assert decode_cursor(None, Keyset) is None


@pytest.mark.parametrize(
    "bad",
    [
        "not-base64!",
        "bm90IGpzb24=",  # not json
        "W10=",  # a json list
        "e30=",  # {} has no id
        "eyJpZCI6ICJ4In0=",  # {"id": "x"} is not an int
    ],
)
def test_a_tampered_cursor_is_400(bad):
    with pytest.raises(ApiError) as error:
        decode_cursor(bad, Keyset)

    assert error.value.status_code == 400
    assert error.value.code == "INVALID_CURSOR"
