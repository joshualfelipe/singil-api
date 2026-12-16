"""Idempotency-Key support for the create endpoints (spec 7.2)."""

from collections.abc import Callable
from uuid import UUID

from fastapi.encoders import jsonable_encoder

from repository import idempotency_repository


def run_once(user_id: UUID, scope: str, key: str | None, create: Callable):
    """Run `create`, or return the reply saved for this key if the request was already done.

    `scope` names the endpoint, so one key can't replay another endpoint's reply.
    Without a key this just runs `create`.
    """
    if not key:
        return create()
    saved_key = f"{scope}:{key}"
    saved = idempotency_repository.find(user_id, saved_key)
    if saved is not None:
        return saved
    result = create()
    idempotency_repository.save(user_id, saved_key, jsonable_encoder(result))
    return result
