import base64
import json

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from controller.auth_controller import get_current_user
from main import app
from tests.factories import (
    BEN_ID,
    EXPENSE_ID,
    GROUP_ID,
    ME,
    NOW,
    overview_row,
    settlement_item,
)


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
    groups_repo.get_version_if_member.return_value = 4
    balances_repo.get_group_overview.side_effect = lambda *args: overview_row()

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
    cursor = {"item_date": "2026-11-02", "created_at": NOW, "id": str(EXPENSE_ID)}
    groups_repo.get_version_if_member.return_value = 4
    balances_repo.get_group_overview.return_value = overview_row(cursor)

    body = client.get(f"/api/v1/groups/{GROUP_ID}/overview").json()

    assert json.loads(base64.urlsafe_b64decode(body["next_cursor"])) == cursor


def test_overview_is_forbidden_for_non_members(client, groups_repo, balances_repo):
    groups_repo.get_version_if_member.return_value = None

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


def etag_for(version: int) -> str:
    return f'"{version}-{ME.user_id.hex}"'


def test_overview_sends_an_etag_for_the_current_version(
    client, groups_repo, balances_repo
):
    groups_repo.get_version_if_member.return_value = 4
    balances_repo.get_group_overview.side_effect = lambda *args: overview_row()

    response = client.get(f"/api/v1/groups/{GROUP_ID}/overview")

    assert response.headers["etag"] == etag_for(4)
    assert response.headers["cache-control"] == "private, no-cache"


def test_overview_is_304_when_the_version_is_unchanged(
    client, groups_repo, balances_repo
):
    groups_repo.get_version_if_member.return_value = 4

    response = client.get(
        f"/api/v1/groups/{GROUP_ID}/overview", headers={"If-None-Match": etag_for(4)}
    )

    assert response.status_code == 304
    assert response.headers["etag"] == etag_for(4)
    assert response.content == b""
    balances_repo.get_group_overview.assert_not_called()


def test_overview_is_200_again_after_the_version_changes(
    client, groups_repo, balances_repo
):
    groups_repo.get_version_if_member.return_value = 4
    balances_repo.get_group_overview.side_effect = lambda *args: overview_row()

    response = client.get(
        f"/api/v1/groups/{GROUP_ID}/overview", headers={"If-None-Match": etag_for(3)}
    )

    assert response.status_code == 200
    balances_repo.get_group_overview.assert_called_once()


def test_overview_304_check_ignores_weak_prefix_and_lists(
    client, groups_repo, balances_repo
):
    groups_repo.get_version_if_member.return_value = 4
    header = f'"other", W/{etag_for(4)}'

    response = client.get(
        f"/api/v1/groups/{GROUP_ID}/overview", headers={"If-None-Match": header}
    )

    assert response.status_code == 304


def test_an_etag_from_another_user_does_not_match(client, groups_repo, balances_repo):
    groups_repo.get_version_if_member.return_value = 4
    balances_repo.get_group_overview.side_effect = lambda *args: overview_row()
    other_users_etag = f'"4-{BEN_ID.hex}"'

    response = client.get(
        f"/api/v1/groups/{GROUP_ID}/overview",
        headers={"If-None-Match": other_users_etag},
    )

    assert response.status_code == 200


def test_overview_suggests_payments_from_everyones_nets_but_hides_the_nets(
    client, groups_repo, balances_repo
):
    groups_repo.get_version_if_member.return_value = 4
    balances_repo.get_group_overview.side_effect = lambda *args: overview_row()

    body = client.get(f"/api/v1/groups/{GROUP_ID}/overview").json()

    assert body["suggested_payments"] == [
        {"from_user": str(BEN_ID), "to_user": str(ME.user_id), "amount_centavos": 5_000}
    ]
    assert "member_nets" not in body


def test_overview_history_can_mix_expenses_and_settlements(
    client, groups_repo, balances_repo
):
    row = overview_row()
    row["history"].append(settlement_item())
    row["settled_count"] = 3
    groups_repo.get_version_if_member.return_value = 4
    balances_repo.get_group_overview.side_effect = lambda *args: row.copy()

    body = client.get(f"/api/v1/groups/{GROUP_ID}/overview").json()

    assert [item["type"] for item in body["history"]] == ["expense", "settlement"]
    assert body["history"][1]["from_user"] == str(BEN_ID)
    assert body["settled_count"] == 3


def test_a_person_who_left_is_named_in_former_members(
    client, groups_repo, balances_repo, mocker
):
    gone = uuid4()
    row = overview_row()
    row["history"][0]["paid_by"] = str(gone)
    groups_repo.get_version_if_member.return_value = 4
    balances_repo.get_group_overview.return_value = row
    names = mocker.patch(
        "handler.former_members.profiles_repository.get_names",
        return_value=[{"user_id": gone, "name": "Cara", "avatar_url": None}],
    )

    body = client.get(f"/api/v1/groups/{GROUP_ID}/overview").json()

    assert body["former_members"] == [
        {"user_id": str(gone), "name": "Cara", "avatar_url": None}
    ]
    names.assert_called_once_with([gone])


def test_no_lookup_when_everyone_in_history_is_a_member(
    client, groups_repo, balances_repo, mocker
):
    groups_repo.get_version_if_member.return_value = 4
    balances_repo.get_group_overview.return_value = overview_row()
    names = mocker.patch("handler.former_members.profiles_repository.get_names")

    body = client.get(f"/api/v1/groups/{GROUP_ID}/overview").json()

    assert body["former_members"] == []
    names.assert_not_called()
