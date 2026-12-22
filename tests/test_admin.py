from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from config import settings
from controller.auth_controller import get_current_user
from dto.auth_dto import CurrentUser
from main import app

ADMIN = CurrentUser(user_id=uuid4(), email="Boss@Example.com", name="Boss")
MEMBER = CurrentUser(user_id=uuid4(), email="ana@example.com", name="Ana")
GROUP_ID = uuid4()


@pytest.fixture(autouse=True)
def admin_emails(monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_EMAILS", "boss@example.com")


@pytest.fixture
def repo(mocker):
    return mocker.patch("handler.admin_handler.admin_repository")


def client_for(user: CurrentUser) -> TestClient:
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


@pytest.fixture(autouse=True)
def clear_overrides():
    yield
    app.dependency_overrides.clear()


def test_a_normal_user_gets_403_on_admin_routes(repo):
    response = client_for(MEMBER).get("/api/v1/admin/groups")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_ADMIN"
    repo.list_groups.assert_not_called()


def test_the_admin_email_matches_regardless_of_case(repo):
    repo.list_groups.return_value = []

    response = client_for(ADMIN).get("/api/v1/admin/groups?q=trip")

    assert response.status_code == 200
    repo.list_groups.assert_called_once_with("trip")


def test_ledger_of_a_missing_group_is_404(repo):
    repo.get_ledger.return_value = None

    response = client_for(ADMIN).get(f"/api/v1/admin/groups/{GROUP_ID}")

    assert response.status_code == 404


def test_view_as_a_non_member_is_404(repo):
    repo.is_group_member.return_value = False

    response = client_for(ADMIN).get(
        f"/api/v1/admin/groups/{GROUP_ID}/as/{uuid4()}/overview"
    )

    assert response.status_code == 404


def test_an_admin_passes_the_member_check_without_being_a_member(mocker):
    mocker.patch(
        "handler.groups_handler.groups_repository"
    ).get_member_ids.return_value = set()
    from handler import groups_handler

    assert groups_handler.get_member_ids(GROUP_ID, ADMIN) == set()


def test_a_normal_non_member_still_fails_the_member_check(mocker):
    mocker.patch(
        "handler.groups_handler.groups_repository"
    ).get_member_ids.return_value = set()
    from error_handlers import ApiError
    from handler import groups_handler

    with pytest.raises(ApiError) as caught:
        groups_handler.get_member_ids(GROUP_ID, MEMBER)

    assert caught.value.code == "NOT_A_MEMBER"


def test_an_admin_cannot_join_through_an_invite_link(mocker):
    repo = mocker.patch("handler.invites_handler.invites_repository")

    response = client_for(ADMIN).post("/api/v1/invites/sometoken/join")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ADMIN_CANNOT_JOIN"
    repo.join.assert_not_called()


def test_an_admin_cannot_create_a_group(mocker):
    repo = mocker.patch("handler.groups_handler.groups_repository")

    response = client_for(ADMIN).post("/api/v1/groups", json={"name": "Trip"})

    assert response.status_code == 403
    repo.create_group.assert_not_called()
