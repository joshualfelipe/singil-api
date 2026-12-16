import pytest
from fastapi.testclient import TestClient

from controller.auth_controller import get_current_user
from main import app
from tests.factories import BEN_ID, GROUP_ID, ME

LINK = f"/api/v1/groups/{GROUP_ID}/invite"


@pytest.fixture
def client():
    app.dependency_overrides[get_current_user] = lambda: ME
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def repo(mocker):
    return mocker.patch("handler.invites_handler.invites_repository")


def test_creator_gets_the_link(client, repo):
    repo.get_creator_and_token.return_value = {"created_by": ME.user_id}
    repo.set_token.return_value = "abc"

    response = client.post(LINK)

    assert response.json() == {"token": "abc"}
    repo.set_token.assert_called_once_with(GROUP_ID, replace=False)


def test_reset_replaces_the_token(client, repo):
    repo.get_creator_and_token.return_value = {"created_by": ME.user_id}
    repo.set_token.return_value = "new"

    client.post(f"{LINK}/reset")

    repo.set_token.assert_called_once_with(GROUP_ID, replace=True)


def test_only_the_creator_can_share(client, repo):
    repo.get_creator_and_token.return_value = {"created_by": BEN_ID}

    response = client.post(LINK)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_GROUP_CREATOR"
    repo.set_token.assert_not_called()


def test_preview_shows_the_group(client, repo):
    repo.preview.return_value = {
        "name": "Trip",
        "member_count": 3,
        "already_member": False,
    }

    response = client.get("/api/v1/invites/abc")

    assert response.json() == {
        "group_name": "Trip",
        "member_count": 3,
        "already_member": False,
    }


def test_join_returns_the_group(client, repo):
    repo.join.return_value = GROUP_ID

    response = client.post("/api/v1/invites/abc/join")

    assert response.json() == {"group_id": str(GROUP_ID)}
    repo.join.assert_called_once_with("abc", ME.user_id)


@pytest.mark.parametrize("call", ["preview", "join"])
def test_unknown_token_is_404(client, repo, call):
    getattr(repo, call).return_value = None

    response = (
        client.get("/api/v1/invites/x")
        if call == "preview"
        else client.post("/api/v1/invites/x/join")
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "INVITE_NOT_FOUND"
