from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from config import settings
from controller.auth_controller import get_current_user
from main import app
from repository.activity_repository import ACTIVITY_PAGE_SIZE
from tests.factories import BEN_ID, EXPENSE_ID, GROUP_ID, ME, NOW

URL = f"/api/v1/groups/{GROUP_ID}/activity"
ADMIN_ID = uuid4()


def entry(entry_id: int, actor) -> dict:
    return {
        "id": entry_id,
        "action": "expense.created",
        "actor": actor,
        "entity_id": str(EXPENSE_ID),
        "before": None,
        "after": {"description": "Dinner"},
        "created_at": NOW,
    }


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_EMAILS", "boss@example.com")
    app.dependency_overrides[get_current_user] = lambda: ME
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def repo(mocker):
    repo = mocker.patch("handler.activity_handler.activity_repository")
    repo.ACTIVITY_PAGE_SIZE = ACTIVITY_PAGE_SIZE
    repo.list_activity.return_value = {
        "is_member": True,
        "items": [entry(3, ADMIN_ID), entry(2, ME.user_id), entry(1, BEN_ID)],
        "former_members": [],
    }
    return repo


def test_only_entries_by_an_admin_are_flagged(client, repo, mocker):
    ids = mocker.patch("handler.auth_handler.profiles_repository.get_ids_by_email")
    ids.return_value = {ADMIN_ID}

    items = client.get(URL).json()["items"]

    assert [item["by_admin"] for item in items] == [True, False, False]


def test_no_entry_is_flagged_when_no_admins_are_configured(
    client, repo, mocker, monkeypatch
):
    monkeypatch.setattr(settings, "ADMIN_EMAILS", "")
    ids = mocker.patch("handler.auth_handler.profiles_repository.get_ids_by_email")

    items = client.get(URL).json()["items"]

    assert [item["by_admin"] for item in items] == [False, False, False]
    ids.assert_not_called()


def test_the_admin_lookup_uses_the_configured_emails(client, repo, mocker):
    ids = mocker.patch("handler.auth_handler.profiles_repository.get_ids_by_email")
    ids.return_value = set()

    client.get(URL)

    assert ids.call_args.args[1] == ["boss@example.com"]
