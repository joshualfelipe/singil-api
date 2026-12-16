import base64
import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from controller.auth_controller import get_current_user
from main import app
from tests.factories import GROUP_ID, ME, overview_row, settlement_item

URL = f"/api/v1/groups/{GROUP_ID}/history"
CURSOR_KEYSET = {
    "item_date": "2026-11-02",
    "created_at": "2026-11-02T01:00:00+00:00",
    "id": str(uuid4()),
}


@pytest.fixture
def client():
    app.dependency_overrides[get_current_user] = lambda: ME
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def repo(mocker):
    repo = mocker.patch("handler.activity_handler.balances_repository")
    repo.get_history_page.side_effect = lambda *args: {
        "is_member": True,
        "page": {
            "items": [overview_row()["history"][0], settlement_item()],
            "next_cursor": None,
        },
    }
    return repo


def cursor_for(keyset: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(keyset).encode()).decode()


def test_history_returns_active_items_by_default(client, repo):
    response = client.get(URL)

    body = response.json()
    assert response.status_code == 200
    assert [item["type"] for item in body["items"]] == ["expense", "settlement"]
    assert body["next_cursor"] is None
    repo.get_history_page.assert_called_once_with(GROUP_ID, ME.user_id, False, None)


def test_the_settled_view_asks_for_settled_items(client, repo):
    client.get(URL, params={"view": "settled"})

    assert repo.get_history_page.call_args.args[2] is True


def test_the_next_cursor_is_opaque_and_can_be_sent_back(client, repo):
    repo.get_history_page.side_effect = lambda *args: {
        "is_member": True,
        "page": {"items": [], "next_cursor": CURSOR_KEYSET},
    }
    next_cursor = client.get(URL).json()["next_cursor"]

    client.get(URL, params={"cursor": next_cursor})

    sent = repo.get_history_page.call_args.args[3]
    # the same instant, re-rendered with Z for UTC
    assert sent == {**CURSOR_KEYSET, "created_at": "2026-11-02T01:00:00Z"}


def test_non_members_are_forbidden(client, repo):
    repo.get_history_page.side_effect = lambda *args: {
        "is_member": False,
        "page": {"items": [], "next_cursor": None},
    }

    response = client.get(URL)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_A_MEMBER"


@pytest.mark.parametrize(
    "cursor", ["garbage", cursor_for({"id": "x"}), cursor_for({"item_date": "nope"})]
)
def test_a_bad_cursor_is_400_without_touching_the_database(client, repo, cursor):
    response = client.get(URL, params={"cursor": cursor})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_CURSOR"
    repo.get_history_page.assert_not_called()


def test_an_unknown_view_is_422(client, repo):
    response = client.get(URL, params={"view": "everything"})

    assert response.status_code == 422


def test_people_who_left_are_named_on_the_page(client, repo):
    gone = uuid4()
    repo.get_history_page.side_effect = lambda *args: {
        "is_member": True,
        "page": {
            "items": [],
            "next_cursor": None,
            "former_members": [
                {"user_id": str(gone), "name": "Cara", "avatar_url": None}
            ],
        },
    }

    body = client.get(URL).json()

    assert body["former_members"] == [
        {"user_id": str(gone), "name": "Cara", "avatar_url": None}
    ]
