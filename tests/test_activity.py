import base64
import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from controller.auth_controller import get_current_user
from main import app
from repository.activity_repository import ACTIVITY_PAGE_SIZE
from tests.factories import BEN_ID, EXPENSE_ID, GROUP_ID, ME, NOW

URL = f"/api/v1/groups/{GROUP_ID}/activity"


def entry(entry_id: int, action="expense.created") -> dict:
    return {
        "id": entry_id,
        "action": action,
        "actor": str(ME.user_id),
        "entity_id": str(EXPENSE_ID),
        "before": None,
        "after": {"description": "Dinner"},
        "created_at": NOW,
    }


def rows(count: int) -> dict:
    ids = range(1000, 1000 - count, -1)
    return {
        "is_member": True,
        "items": [entry(entry_id) for entry_id in ids],
        "former_members": [],
    }


@pytest.fixture
def client():
    app.dependency_overrides[get_current_user] = lambda: ME
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def repo(mocker):
    repo = mocker.patch("handler.activity_handler.activity_repository")
    repo.ACTIVITY_PAGE_SIZE = ACTIVITY_PAGE_SIZE
    repo.list_activity.return_value = rows(3)
    return repo


def test_activity_returns_entries_newest_first(client, repo):
    response = client.get(URL)

    body = response.json()
    assert response.status_code == 200
    assert [e["id"] for e in body["items"]] == [1000, 999, 998]
    assert body["items"][0]["action"] == "expense.created"
    assert body["next_cursor"] is None
    repo.list_activity.assert_called_once_with(GROUP_ID, ME.user_id, None)


def test_a_full_page_with_more_behind_it_has_a_next_cursor(client, repo):
    repo.list_activity.return_value = rows(ACTIVITY_PAGE_SIZE + 1)

    body = client.get(URL).json()

    assert len(body["items"]) == ACTIVITY_PAGE_SIZE
    keyset = json.loads(base64.urlsafe_b64decode(body["next_cursor"]))
    assert keyset == {"id": body["items"][-1]["id"]}


def test_exactly_one_page_has_no_next_cursor(client, repo):
    repo.list_activity.return_value = rows(ACTIVITY_PAGE_SIZE)

    body = client.get(URL).json()

    assert len(body["items"]) == ACTIVITY_PAGE_SIZE
    assert body["next_cursor"] is None


def test_the_cursor_is_sent_back_as_the_last_seen_id(client, repo):
    repo.list_activity.return_value = rows(ACTIVITY_PAGE_SIZE + 1)
    next_cursor = client.get(URL).json()["next_cursor"]

    client.get(URL, params={"cursor": next_cursor})

    assert repo.list_activity.call_args.args[2] == 1001 - ACTIVITY_PAGE_SIZE


def test_non_members_are_forbidden(client, repo):
    repo.list_activity.return_value = {
        "is_member": False,
        "items": [],
        "former_members": [],
    }

    response = client.get(URL)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_A_MEMBER"


def test_a_bad_cursor_is_400_without_touching_the_database(client, repo):
    response = client.get(URL, params={"cursor": "garbage"})

    assert response.status_code == 400
    repo.list_activity.assert_not_called()


def test_a_member_added_entry_can_have_no_snapshot_before(client, repo):
    added = entry(5, "member.added") | {"entity_id": str(BEN_ID), "actor": str(uuid4())}
    repo.list_activity.return_value = {
        "is_member": True,
        "items": [added],
        "former_members": [],
    }

    response = client.get(URL)

    assert response.json()["items"][0]["entity_id"] == str(BEN_ID)


def test_people_who_left_are_named_on_the_page(client, repo):
    gone = uuid4()
    repo.list_activity.return_value = rows(1) | {
        "former_members": [{"user_id": gone, "name": "Cara", "avatar_url": None}]
    }

    body = client.get(URL).json()

    assert body["former_members"] == [
        {"user_id": str(gone), "name": "Cara", "avatar_url": None}
    ]
