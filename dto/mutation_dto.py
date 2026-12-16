"""The shape every mutation returns (spec 7.2)."""

from typing import Generic, TypeVar

from pydantic import BaseModel

from dto.groups_dto import GroupOverviewResponse

Item = TypeVar("Item")


class MutationResponse(BaseModel, Generic[Item]):
    """The changed item plus the fresh group overview, so the screen needs no refetch."""

    item: Item
    overview: GroupOverviewResponse
