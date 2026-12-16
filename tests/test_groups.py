from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from controller.auth_controller import get_current_user
from dto.auth_dto import CurrentUser, ProfileResponse
from main import app

USER = CurrentUser(
    user_id=uuid4(), email="ana@example.com", name="Ana Cruz", avatar_url=None
)
NOW = datetime(2026, 12, 16, tzinfo=timezone.utc)
PROFILE = ProfileResponse(
    id=USER.user_id,
    name="Ana Cruz",
    email="ana@example.com",
    avatar_url=None,
    created_at=NOW,
)


def group_row(name="Trip") -> dict:
    return {
        "id": uuid4(),
        "name": name,
        "created_by": USER.user_id,
        "version": 0,
        "created_at": NOW,
    }


@pytest.fixture
def client():
    app.dependency_overrides[get_current_user] = lambda: USER
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def repo(mocker):
    mocker.patch(
        "handler.groups_handler.auth_handler.get_or_create_profile",
        return_value=PROFILE,
    )
    return mocker.patch("handler.groups_handler.groups_repository")


def test_create_group_returns_group_with_creator_as_member(client, repo):
    repo.create_group.return_value = group_row("Trip")

    response = client.post("/api/v1/groups", json={"name": "Trip"})

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Trip"
    assert body["created_by"] == str(USER.user_id)
    assert [m["user_id"] for m in body["members"]] == [str(USER.user_id)]
    repo.create_group.assert_called_once_with("Trip", USER.user_id)


def test_create_group_trims_the_name(client, repo):
    repo.create_group.return_value = group_row("Trip")

    client.post("/api/v1/groups", json={"name": "  Trip  "})

    repo.create_group.assert_called_once_with("Trip", USER.user_id)


@pytest.mark.parametrize("name", ["", "   ", "x" * 81])
def test_create_group_rejects_bad_names(client, repo, name):
    response = client.post("/api/v1/groups", json={"name": name})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    repo.create_group.assert_not_called()


def test_create_group_requires_a_token():
    response = TestClient(app).post("/api/v1/groups", json={"name": "Trip"})

    assert response.status_code == 401
