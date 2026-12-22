from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from controller.auth_controller import get_current_user
from dto.auth_dto import CurrentUser
from main import app

USER = CurrentUser(
    user_id=uuid4(), email="ana@example.com", name="Ana Cruz", avatar_url=None
)


def me_row(**overrides) -> dict:
    row = {
        "id": USER.user_id,
        "name": "Ana Cruz",
        "email": "ana@example.com",
        "avatar_url": None,
        "created_at": datetime(2026, 12, 16, tzinfo=timezone.utc),
        "groups": [],
    }
    return row | overrides


@pytest.fixture
def client():
    app.dependency_overrides[get_current_user] = lambda: USER
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def repo(mocker):
    return mocker.patch("handler.auth_handler.profiles_repository")


def test_me_returns_the_profile(client, repo):
    repo.get_me.return_value = me_row()

    response = client.get("/api/v1/me")

    assert response.status_code == 200
    assert response.json()["email"] == "ana@example.com"


def test_me_passes_the_token_claims_so_first_sign_in_creates_the_profile(client, repo):
    repo.get_me.return_value = me_row()

    client.get("/api/v1/me")

    repo.get_me.assert_called_once_with(
        USER.user_id, "Ana Cruz", "ana@example.com", None
    )


def test_me_lists_my_groups(client, repo):
    group_id = uuid4()
    creator_id = str(uuid4())
    repo.get_me.return_value = me_row(
        groups=[
            {
                "id": str(group_id),
                "name": "Trip",
                "created_by": creator_id,
                "currency": "PHP",
                "member_count": 3,
                "my_net_centavos": -2_500,
            }
        ]
    )

    response = client.get("/api/v1/me")

    assert response.json()["groups"] == [
        {
            "id": str(group_id),
            "name": "Trip",
            "created_by": creator_id,
            "currency": "PHP",
            "member_count": 3,
            "my_net_centavos": -2_500,
            "hidden": False,
        }
    ]


def test_me_requires_a_token():
    response = TestClient(app).get("/api/v1/me")

    assert response.status_code == 401


def test_update_name_saves_the_trimmed_name(client, repo):
    repo.update_name.return_value = me_row(name="Ana Reyes")

    response = client.patch("/api/v1/me", json={"name": "  Ana Reyes "})

    assert response.status_code == 200
    assert response.json()["item"]["name"] == "Ana Reyes"
    repo.update_name.assert_called_once_with(USER.user_id, "Ana Reyes")


@pytest.mark.parametrize("name", ["", "   ", "x" * 61])
def test_update_name_rejects_a_blank_or_long_name(client, repo, name):
    response = client.patch("/api/v1/me", json={"name": name})

    assert response.status_code == 422
    repo.update_name.assert_not_called()


def test_update_name_requires_a_token():
    response = TestClient(app).patch("/api/v1/me", json={"name": "Ana"})

    assert response.status_code == 401
