"""Opaque pagination cursors: a small JSON object, base64-encoded."""

import base64
import binascii
import json
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from error_handlers import ApiError

Keyset = TypeVar("Keyset", bound=BaseModel)


def encode_cursor(cursor: dict | None) -> str | None:
    """An opaque string for the keyset of the last row shown, None on the last page."""
    if cursor is None:
        return None
    return base64.urlsafe_b64encode(json.dumps(cursor).encode()).decode()


def decode_cursor(cursor: str | None, keyset: type[Keyset]) -> Keyset | None:
    """The keyset inside a cursor from encode_cursor; 400 if it is not a valid one."""
    if cursor is None:
        return None
    try:
        return keyset.model_validate(
            json.loads(base64.urlsafe_b64decode(cursor.encode()))
        )
    except (binascii.Error, ValueError, ValidationError):
        raise ApiError(400, "INVALID_CURSOR", "That page link is not valid")
