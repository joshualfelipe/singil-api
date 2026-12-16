"""Invite link DTOs."""

from uuid import UUID

from pydantic import BaseModel


class InviteLink(BaseModel):
    token: str


class InvitePreview(BaseModel):
    group_name: str
    member_count: int
    already_member: bool


class JoinResult(BaseModel):
    group_id: UUID
