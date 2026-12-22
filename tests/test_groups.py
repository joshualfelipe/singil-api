from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from controller.auth_controller import get_current_user
from dto.auth_dto import CurrentUser, ProfileResponse
from main import app
from tests.factories import overview_row

USER = CurrentUser(
    user_id=uuid4(), email="ana@example.com", name="Ana Cruz", avatar_url=None
)
NOW = datetime(2026, 12, 16, tzinfo=timezone.utc)
PROFILE = ProfileResponse(
    id=USER.user_id,
    name="Ana Cruz",
    email="ana@example.com",
    avatar_url=None,
    created_at=NOW,
)


def group_row(name="Trip") -> dict:
    return {
        "id": uuid4(),
        "name": name,
        "created_by": USER.user_id,
        "currency": "PHP",
        "version": 0,
        "created_at": NOW,
    }


@pytest.fixture
def client():
    app.dependency_overrides[get_current_user] = lambda: USER
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def repo(mocker):
    mocker.patch(
        "handler.groups_handler.auth_handler.get_or_create_profile",
        return_value=PROFILE,
    )
    mocker.patch(
        "handler.groups_handler.balances_repository.get_group_overview",
        side_effect=lambda *args: overview_row(),
    )
    return mocker.patch("handler.groups_handler.groups_repository")


def test_create_group_returns_group_with_creator_as_member(client, repo):
    repo.create_group.return_value = group_row("Trip")

    response = client.post("/api/v1/groups", json={"name": "Trip"})

    assert response.status_code == 201
    item = response.json()["item"]
    assert item["name"] == "Trip"
    assert item["created_by"] == str(USER.user_id)
    assert [m["user_id"] for m in item["members"]] == [str(USER.user_id)]
    repo.create_group.assert_called_once_with("Trip", "PHP", USER.user_id)


def test_create_group_trims_the_name(client, repo):
    repo.create_group.return_value = group_row("Trip")

    client.post("/api/v1/groups", json={"name": "  Trip  "})

    repo.create_group.assert_called_once_with("Trip", "PHP", USER.user_id)


def test_create_group_also_returns_the_fresh_overview(client, repo):
    repo.create_group.return_value = group_row("Trip")

    response = client.post("/api/v1/groups", json={"name": "Trip"})

    assert response.json()["overview"]["group"]["name"] == "Trip"


@pytest.mark.parametrize("name", ["", "   ", "x" * 81])
def test_create_group_rejects_bad_names(client, repo, name):
    response = client.post("/api/v1/groups", json={"name": name})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    repo.create_group.assert_not_called()


def test_create_group_requires_a_token():
    response = TestClient(app).post("/api/v1/groups", json={"name": "Trip"})

    assert response.status_code == 401


def renamed_group(name="Barkada") -> dict:
    return group_row(name)


def test_update_group_returns_the_group_and_the_fresh_overview(client, repo):
    repo.update_group.return_value = renamed_group("Barkada")
    group_id = uuid4()

    response = client.patch(f"/api/v1/groups/{group_id}", json={"name": "  Barkada  "})

    body = response.json()
    assert response.status_code == 200
    assert body["item"]["name"] == "Barkada"
    assert body["overview"]["group"]["name"] == "Trip"
    repo.update_group.assert_called_once_with(
        group_id, "Barkada", None, USER.user_id, False
    )


def test_update_group_is_forbidden_for_non_members(client, repo):
    repo.update_group.return_value = None

    response = client.patch(f"/api/v1/groups/{uuid4()}", json={"name": "Barkada"})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_A_MEMBER"


@pytest.mark.parametrize("name", ["", "   ", "x" * 81])
def test_update_group_rejects_bad_names(client, repo, name):
    response = client.patch(f"/api/v1/groups/{uuid4()}", json={"name": name})

    assert response.status_code == 422
    repo.update_group.assert_not_called()


def test_update_group_logs_the_old_and_new_name(mocker):
    from repository import groups_repository

    conn = mocker.MagicMock()
    conn.execute.return_value.fetchone.return_value = {
        **group_row("Barkada"),
        "old_name": "Trip",
        "old_currency": "PHP",
    }
    borrow = mocker.patch("repository.groups_repository.db_service.get_connection")
    borrow.return_value.__enter__.return_value = conn
    log = mocker.patch("repository.groups_repository.activity_repository.log_activity")
    group_id = uuid4()

    group = groups_repository.update_group(group_id, "Barkada", None, USER.user_id)

    assert "old_name" not in group
    assert log.call_args.args[1:] == (
        group_id,
        USER.user_id,
        "group.renamed",
        group_id,
        {"name": "Trip"},
        {"name": "Barkada"},
    )


def test_update_group_requires_a_token():
    response = TestClient(app).patch(f"/api/v1/groups/{uuid4()}", json={"name": "A"})

    assert response.status_code == 401


def deletion_facts(**overrides) -> dict:
    return {
        "created_by": USER.user_id,
        "actor_is_member": True,
        "has_open_balance": False,
        **overrides,
    }


def run_deletion_with(repo, facts):
    """The mocked repository still runs the handler's check, like the real one."""
    repo.delete_group.side_effect = lambda group_id, actor_id, check, is_admin: check(
        facts
    )


def test_delete_group_by_the_creator(client, repo):
    run_deletion_with(repo, deletion_facts())
    group_id = uuid4()

    response = client.delete(f"/api/v1/groups/{group_id}")

    assert response.status_code == 200
    assert response.json() == {"item": {"message": "Group deleted."}}
    assert repo.delete_group.call_args.args[:2] == (group_id, USER.user_id)


def test_delete_group_is_forbidden_for_other_members(client, repo):
    run_deletion_with(repo, deletion_facts(created_by=uuid4()))

    response = client.delete(f"/api/v1/groups/{uuid4()}")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_CREATOR"


def test_delete_group_is_forbidden_for_non_members_and_missing_groups(client, repo):
    run_deletion_with(repo, deletion_facts(created_by=None, actor_is_member=False))

    response = client.delete(f"/api/v1/groups/{uuid4()}")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_A_MEMBER"


def test_delete_group_is_blocked_while_anyone_has_a_balance(client, repo):
    run_deletion_with(repo, deletion_facts(has_open_balance=True))

    response = client.delete(f"/api/v1/groups/{uuid4()}")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "BALANCE_NOT_ZERO"


def test_delete_group_requires_a_token():
    assert TestClient(app).delete(f"/api/v1/groups/{uuid4()}").status_code in (401, 403)


def transfer_facts(**overrides) -> dict:
    return {
        "created_by": USER.user_id,
        "actor_is_member": True,
        "new_owner_is_member": True,
        "actor_name": "Ana",
        "new_owner_name": "Ben",
        **overrides,
    }


def run_transfer_with(repo, facts):
    """The mocked repository still runs the handler's check, like the real one."""

    def transfer(group_id, actor_id, new_owner_id, check, is_admin):
        check(facts)
        return group_row()

    repo.transfer_ownership.side_effect = transfer


def transfer(client, new_owner_id=None):
    return client.post(
        f"/api/v1/groups/{uuid4()}/transfer-ownership",
        json={"new_owner_id": str(new_owner_id or uuid4())},
    )


def test_the_creator_can_hand_the_group_to_a_member(client, repo):
    run_transfer_with(repo, transfer_facts())
    new_owner = uuid4()

    response = transfer(client, new_owner)

    assert response.status_code == 200
    assert response.json()["overview"]["group"]["name"] == "Trip"
    assert repo.transfer_ownership.call_args.args[1:3] == (USER.user_id, new_owner)


@pytest.mark.parametrize(
    ("facts", "status", "code"),
    [
        ({"actor_is_member": False}, 403, "NOT_A_MEMBER"),
        ({"created_by": uuid4()}, 403, "NOT_CREATOR"),
        ({"new_owner_is_member": False}, 404, "MEMBER_NOT_FOUND"),
    ],
)
def test_a_transfer_is_refused_when_the_check_fails(client, repo, facts, status, code):
    run_transfer_with(repo, transfer_facts(**facts))

    response = transfer(client)

    assert response.status_code == status
    assert response.json()["error"]["code"] == code


def test_a_creator_cannot_hand_the_group_to_themselves(client, repo):
    run_transfer_with(repo, transfer_facts())

    response = transfer(client, USER.user_id)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "ALREADY_OWNER"


def test_transfer_requires_a_token():
    response = TestClient(app).post(
        f"/api/v1/groups/{uuid4()}/transfer-ownership",
        json={"new_owner_id": str(uuid4())},
    )

    assert response.status_code == 401


def test_create_group_takes_a_currency(client, repo):
    repo.create_group.return_value = {**group_row("Trip"), "currency": "JPY"}

    response = client.post("/api/v1/groups", json={"name": "Trip", "currency": "JPY"})

    assert response.json()["item"]["currency"] == "JPY"
    repo.create_group.assert_called_once_with("Trip", "JPY", USER.user_id)


def test_create_group_rejects_an_unknown_currency(client, repo):
    response = client.post("/api/v1/groups", json={"name": "Trip", "currency": "XYZ"})

    assert response.status_code == 422
    repo.create_group.assert_not_called()


def test_update_group_logs_a_currency_change(mocker):
    from repository import groups_repository

    conn = mocker.MagicMock()
    conn.execute.return_value.fetchone.return_value = {
        **group_row("Trip"),
        "currency": "USD",
        "old_name": "Trip",
        "old_currency": "PHP",
    }
    borrow = mocker.patch("repository.groups_repository.db_service.get_connection")
    borrow.return_value.__enter__.return_value = conn
    log = mocker.patch("repository.groups_repository.activity_repository.log_activity")

    groups_repository.update_group(uuid4(), "Trip", "USD", USER.user_id)

    log.assert_called_once()
    assert log.call_args.args[3] == "group.currency_changed"
    assert log.call_args.args[5:] == ({"currency": "PHP"}, {"currency": "USD"})
