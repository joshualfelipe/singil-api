"""Member logic (spec D3, 8)."""

from uuid import UUID


def add_member(group_id: UUID, request, user):
    """Add by email; the response never reveals whether the email has an account."""
    raise NotImplementedError  # TODO
