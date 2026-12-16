"""Member DTOs (spec D3, 8)."""

from typing import Annotated

from pydantic import BaseModel, StringConstraints

Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=320,
        pattern=r"^[^@\s]+@[^@\s]+$",
    ),
]


class AddMemberRequest(BaseModel):
    email: Email


class AddMemberResult(BaseModel):
    """The same message whether or not the email has an account (spec 8)."""

    message: str


class RemoveMemberResult(BaseModel):
    message: str
