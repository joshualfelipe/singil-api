from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from controller.auth_controller import get_current_user
from dto.groups_dto import GroupOverviewResponse
from main import app
from tests.factories import BEN_ID, GROUP_ID, ME, overview_row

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
        GROUP_ID, ME.user_id, "ben@example.com", False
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


REMOVE_URL = f"/api/v1/groups/{GROUP_ID}/members/{BEN_ID}"


def facts(**overrides) -> dict:
    """What the repository reads before deleting: ME created the group, Ben is in it."""
    return {
        "created_by": ME.user_id,
        "actor_is_member": True,
        "target_name": "Ben",
        "net_centavos": 0,
    } | overrides


def run_check_on(repo, repo_facts: dict) -> None:
    """Make the mocked repository run the handler's check like the real one does."""

    def fake_remove(group_id, actor_id, target_id, check, is_admin):
        check(repo_facts)
        return repo_facts

    repo.remove_member.side_effect = fake_remove


def test_creator_removes_a_member_with_a_zero_balance(client, repo):
    run_check_on(repo, facts())

    response = client.delete(REMOVE_URL)

    assert response.status_code == 200
    body = response.json()
    assert body["item"]["message"] == "Ben was removed from the group."
    assert body["overview"]["group"]["name"] == "Trip"
    args = repo.remove_member.call_args.args
    assert args[:3] == (GROUP_ID, ME.user_id, BEN_ID)


def test_removal_is_creator_only(client, repo):
    run_check_on(repo, facts(created_by=uuid4()))

    response = client.delete(REMOVE_URL)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_GROUP_CREATOR"


def test_outsider_cannot_remove_anyone(client, repo):
    run_check_on(repo, facts(actor_is_member=False, created_by=None))

    response = client.delete(REMOVE_URL)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_A_MEMBER"


def test_creator_cannot_remove_themselves(client, repo):
    run_check_on(repo, facts())

    response = client.delete(f"/api/v1/groups/{GROUP_ID}/members/{ME.user_id}")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "CANNOT_REMOVE_CREATOR"


def test_removing_someone_who_is_not_a_member_is_404(client, repo):
    run_check_on(repo, facts(target_name=None))

    response = client.delete(REMOVE_URL)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "MEMBER_NOT_FOUND"


@pytest.mark.parametrize("net", [5_000, -5_000])
def test_removal_is_blocked_while_a_balance_is_open(client, repo, net):
    run_check_on(repo, facts(net_centavos=net))

    response = client.delete(REMOVE_URL)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "BALANCE_NOT_ZERO"
    assert "Settle up" in response.json()["error"]["message"]


def test_invalid_user_id_is_422(client, repo):
    response = client.delete(f"/api/v1/groups/{GROUP_ID}/members/not-a-uuid")

    assert response.status_code == 422
    repo.remove_member.assert_not_called()


LEAVE_URL = f"/api/v1/groups/{GROUP_ID}/members/me"


def leaving_facts(**overrides) -> dict:
    """The caller (ME) is an ordinary member; somebody else created the group."""
    return facts(created_by=uuid4(), target_name=ME.name) | overrides


def run_leave_check_on(repo, repo_facts: dict) -> None:
    def fake_leave(group_id, user_id, check):
        check(repo_facts)
        return repo_facts

    repo.leave_group.side_effect = fake_leave


def test_a_member_with_a_zero_balance_can_leave(client, repo):
    run_leave_check_on(repo, leaving_facts())

    response = client.delete(LEAVE_URL)

    assert response.status_code == 200
    assert response.json() == {"item": {"message": "You left the group."}}
    assert repo.leave_group.call_args.args[:2] == (GROUP_ID, ME.user_id)
    repo.remove_member.assert_not_called()


def test_leaving_returns_no_overview(client, repo):
    run_leave_check_on(repo, leaving_facts())

    response = client.delete(LEAVE_URL)

    assert "overview" not in response.json()


def test_the_creator_cannot_leave(client, repo):
    run_leave_check_on(repo, leaving_facts(created_by=ME.user_id))

    response = client.delete(LEAVE_URL)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "CREATOR_CANNOT_LEAVE"


def test_an_outsider_cannot_leave(client, repo):
    run_leave_check_on(repo, leaving_facts(actor_is_member=False, target_name=None))

    response = client.delete(LEAVE_URL)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_A_MEMBER"


@pytest.mark.parametrize("net", [5_000, -5_000])
def test_leaving_is_blocked_while_a_balance_is_open(client, repo, net):
    run_leave_check_on(repo, leaving_facts(net_centavos=net))

    response = client.delete(LEAVE_URL)

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "BALANCE_NOT_ZERO"
    assert "Settle up" in error["message"]


def test_me_is_not_read_as_a_user_id(client, repo):
    run_leave_check_on(repo, leaving_facts())

    assert client.delete(LEAVE_URL).status_code != 422
