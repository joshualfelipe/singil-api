import base64
import json

import pytest
from fastapi.testclient import TestClient

from controller.auth_controller import get_current_user
from main import app
from tests.factories import BEN_ID, EXPENSE_ID, GROUP_ID, ME, NOW, overview_row


@pytest.fixture
def client():
    app.dependency_overrides[get_current_user] = lambda: ME
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def groups_repo(mocker):
    return mocker.patch("handler.groups_handler.groups_repository")


@pytest.fixture
def balances_repo(mocker):
    return mocker.patch("handler.groups_handler.balances_repository")


def test_overview_returns_the_screen_for_a_member(client, groups_repo, balances_repo):
    groups_repo.is_member.return_value = True
    balances_repo.get_group_overview.return_value = overview_row()

    response = client.get(f"/api/v1/groups/{GROUP_ID}/overview")

    body = response.json()
    assert response.status_code == 200
    assert body["group"]["name"] == "Trip"
    assert body["my_net_centavos"] == 5_000
    assert body["my_balances"] == [{"user_id": str(BEN_ID), "balance_centavos": 5_000}]
    assert body["history"][0]["description"] == "Dinner"
    assert body["next_cursor"] is None
    balances_repo.get_group_overview.assert_called_once_with(GROUP_ID, ME.user_id)


def test_overview_encodes_the_next_cursor_as_an_opaque_string(
    client, groups_repo, balances_repo
):
    cursor = {"expense_date": "2026-11-02", "created_at": NOW, "id": str(EXPENSE_ID)}
    groups_repo.is_member.return_value = True
    balances_repo.get_group_overview.return_value = overview_row(cursor)

    body = client.get(f"/api/v1/groups/{GROUP_ID}/overview").json()

    assert json.loads(base64.urlsafe_b64decode(body["next_cursor"])) == cursor


def test_overview_is_forbidden_for_non_members(client, groups_repo, balances_repo):
    groups_repo.is_member.return_value = False

    response = client.get(f"/api/v1/groups/{GROUP_ID}/overview")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_A_MEMBER"
    balances_repo.get_group_overview.assert_not_called()


def test_overview_rejects_a_malformed_group_id(client):
    response = client.get("/api/v1/groups/not-a-uuid/overview")

    assert response.status_code == 422


def test_overview_requires_a_token():
    response = TestClient(app).get(f"/api/v1/groups/{GROUP_ID}/overview")

    assert response.status_code == 401
