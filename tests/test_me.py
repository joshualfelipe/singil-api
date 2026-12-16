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


def profile_row(**overrides) -> dict:
    row = {
        "id": USER.user_id,
        "name": "Ana Cruz",
        "email": "ana@example.com",
        "avatar_url": None,
        "created_at": datetime(2026, 12, 16, tzinfo=timezone.utc),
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


def test_me_returns_existing_profile_without_creating(client, repo):
    repo.get_profile.return_value = profile_row()

    response = client.get("/api/v1/me")

    assert response.status_code == 200
    assert response.json()["email"] == "ana@example.com"
    repo.create_profile.assert_not_called()


def test_me_creates_profile_on_first_sign_in(client, repo):
    repo.get_profile.side_effect = [None, profile_row()]

    response = client.get("/api/v1/me")

    assert response.status_code == 200
    repo.create_profile.assert_called_once_with(
        USER.user_id, "Ana Cruz", "ana@example.com", None
    )


def test_me_requires_a_token():
    response = TestClient(app).get("/api/v1/me")

    assert response.status_code == 401
