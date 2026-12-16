from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from controller.auth_controller import get_current_user
from dto.groups_dto import GroupOverviewResponse
from main import app
from tests.factories import GROUP_ID, ME, overview_row

URL = f"/api/v1/groups/{GROUP_ID}/members"


@pytest.fixture
def client():
    app.dependency_overrides[get_current_user] = lambda: ME
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def repo(mocker):
    mocker.patch(
        "handler.members_handler.groups_handler.build_overview",
        side_effect=lambda group_id, user_id: _overview(),
    )
    return mocker.patch("handler.members_handler.members_repository")


def _overview():
    return GroupOverviewResponse.model_validate(
        {**overview_row(), "suggested_payments": []}
    )


def result(actor_is_member=True, added_user_id=None):
    return {
        "actor_is_member": actor_is_member,
        "added_user_id": added_user_id,
        "added_name": None,
    }


def test_add_member_lowercases_and_trims_the_email(client, repo):
    repo.add_member_by_email.return_value = result(added_user_id=uuid4())

    response = client.post(URL, json={"email": "  Ben@Example.COM "})

    assert response.status_code == 200
    repo.add_member_by_email.assert_called_once_with(
        GROUP_ID, ME.user_id, "ben@example.com"
    )


def test_message_is_the_same_when_the_email_has_no_account(client, repo):
    repo.add_member_by_email.return_value = result(added_user_id=uuid4())
    found = client.post(URL, json={"email": "ben@example.com"}).json()

    repo.add_member_by_email.return_value = result(added_user_id=None)
    missing = client.post(URL, json={"email": "nobody@example.com"}).json()

    assert found["item"] == missing["item"]


def test_adding_an_existing_member_succeeds(client, repo):
    repo.add_member_by_email.return_value = result(added_user_id=None)

    response = client.post(URL, json={"email": "ben@example.com"})

    assert response.status_code == 200
    assert response.json()["overview"]["group"]["name"] == "Trip"


def test_non_member_is_forbidden(client, repo):
    repo.add_member_by_email.return_value = result(actor_is_member=False)

    response = client.post(URL, json={"email": "ben@example.com"})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_A_MEMBER"


def test_invalid_email_is_422(client, repo):
    response = client.post(URL, json={"email": "not-an-email"})

    assert response.status_code == 422
    repo.add_member_by_email.assert_not_called()
