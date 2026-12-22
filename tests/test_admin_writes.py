from datetime import date, datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from config import settings
from controller.auth_controller import get_current_user
from dto.auth_dto import CurrentUser
from main import app
from tests.factories import BEN_ID, EXPENSE_ID, GROUP_ID, ME, overview_row

ADMIN = CurrentUser(user_id=uuid4(), email="Boss@Example.com", name="Boss")
CAL_ID = uuid4()
NOW = datetime(2026, 12, 16, tzinfo=timezone.utc)
SETTLEMENT_ID = uuid4()
GROUP_URL = f"/api/v1/groups/{GROUP_ID}"
EXPENSE_URL = f"/api/v1/expenses/{EXPENSE_ID}"
SEEN = "2026-12-16T00:00:00+00:00"


@pytest.fixture(autouse=True)
def admin_emails(monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_EMAILS", "boss@example.com")


@pytest.fixture(autouse=True)
def clear_overrides():
    yield
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def overview(mocker):
    repo = mocker.patch("handler.groups_handler.balances_repository")
    repo.get_group_overview.side_effect = lambda *args: overview_row()
    return repo


def client_for(user: CurrentUser) -> TestClient:
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


def stored_expense() -> dict:
    return {
        "id": EXPENSE_ID,
        "group_id": GROUP_ID,
        "description": "Dinner",
        "amount_centavos": 10_000,
        "paid_by": ME.user_id,
        "expense_date": date(2026, 12, 16),
        "split_type": "equal",
        "note": None,
        "created_by": ME.user_id,
        "created_at": NOW,
        "updated_at": NOW,
        "deleted_at": None,
        "involved": False,
        "splits": [
            {"user_id": ME.user_id, "share_centavos": 5_000},
            {"user_id": BEN_ID, "share_centavos": 5_000},
        ],
    }


def expense_body(**overrides) -> dict:
    body = {
        "description": "Dinner",
        "amount_centavos": 10_000,
        "paid_by": str(ME.user_id),
        "expense_date": "2026-12-16",
        "split_type": "equal",
        "participants": [{"user_id": str(ME.user_id)}, {"user_id": str(BEN_ID)}],
        "expected_updated_at": SEEN,
    }
    return body | overrides


def stored_settlement(**overrides) -> dict:
    row = {
        "id": SETTLEMENT_ID,
        "group_id": GROUP_ID,
        "from_user": ME.user_id,
        "to_user": BEN_ID,
        "amount_centavos": 5_000,
        "settled_on": date(2026, 12, 16),
        "created_by": ME.user_id,
        "created_at": NOW,
        "deleted_at": None,
    }
    return row | overrides


@pytest.fixture
def groups_repo(mocker):
    repo = mocker.patch("handler.groups_handler.groups_repository")
    repo.get_member_ids.return_value = {ME.user_id, BEN_ID, CAL_ID}
    return repo


@pytest.fixture
def expenses_repo(mocker):
    repo = mocker.patch("handler.expenses_handler.expenses_repository")
    repo.get_expense.return_value = stored_expense()
    repo.insert_expense.return_value = stored_expense()
    repo.update_expense.return_value = stored_expense()
    deleted = {**stored_expense(), "deleted_at": NOW}
    del deleted["splits"]
    repo.soft_delete.return_value = deleted
    return repo


@pytest.fixture
def settlements_repo(mocker):
    return mocker.patch("handler.settlements_handler.settlements_repository")


# expenses


def test_admin_creates_an_expense_in_a_group_they_are_not_in(
    groups_repo, expenses_repo
):
    response = client_for(ADMIN).post(
        f"{GROUP_URL}/expenses", json=expense_body(expected_updated_at=None)
    )

    assert response.status_code == 201
    data = expenses_repo.insert_expense.call_args.args[1]
    assert data["created_by"] == ADMIN.user_id


def test_a_normal_non_member_cannot_create_an_expense(groups_repo, expenses_repo):
    outsider = CurrentUser(user_id=uuid4(), email="out@example.com", name="Out")

    response = client_for(outsider).post(
        f"{GROUP_URL}/expenses", json=expense_body(expected_updated_at=None)
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_A_MEMBER"
    expenses_repo.insert_expense.assert_not_called()


def test_admin_edits_an_expense_they_are_not_involved_in(groups_repo, expenses_repo):
    response = client_for(ADMIN).patch(EXPENSE_URL, json=expense_body())

    assert response.status_code == 200
    expenses_repo.update_expense.assert_called_once()


def test_admin_deletes_an_expense_they_are_not_involved_in(expenses_repo):
    response = client_for(ADMIN).delete(EXPENSE_URL)

    assert response.status_code == 200
    expenses_repo.soft_delete.assert_called_once()


def test_an_uninvolved_member_cannot_edit_or_delete_an_expense(
    groups_repo, expenses_repo
):
    client = client_for(CurrentUser(user_id=CAL_ID, email="cal@example.com", name="C"))

    edited = client.patch(EXPENSE_URL, json=expense_body())
    deleted = client.delete(EXPENSE_URL)

    assert edited.status_code == deleted.status_code == 403
    assert edited.json()["error"]["code"] == "NOT_INVOLVED"
    expenses_repo.update_expense.assert_not_called()
    expenses_repo.soft_delete.assert_not_called()


# settlements


def test_admin_records_a_payment_between_two_other_members(
    groups_repo, settlements_repo
):
    settlements_repo.insert_settlement.return_value = stored_settlement()
    body = {"from_user": str(ME.user_id), "to_user": str(BEN_ID), "amount_centavos": 5}

    response = client_for(ADMIN).post(f"{GROUP_URL}/settlements", json=body)

    assert response.status_code == 201
    data = settlements_repo.insert_settlement.call_args.args[1]
    assert data["created_by"] == ADMIN.user_id


def test_admin_undoes_a_payment_they_are_not_part_of(settlements_repo):
    settlements_repo.get_settlement.return_value = stored_settlement()
    settlements_repo.soft_delete.return_value = stored_settlement(deleted_at=NOW)

    response = client_for(ADMIN).delete(f"/api/v1/settlements/{SETTLEMENT_ID}")

    assert response.status_code == 200
    settlements_repo.soft_delete.assert_called_once()


# members and group


@pytest.fixture
def members_repo(mocker):
    return mocker.patch("handler.members_handler.members_repository")


def member_facts(**overrides) -> dict:
    return {
        "created_by": ME.user_id,
        "actor_is_member": True,
        "target_name": "Ben",
        "net_centavos": 0,
    } | overrides


def run_removal(members_repo, facts: dict) -> None:
    def fake_remove(group_id, actor_id, target_id, check, is_admin):
        check(facts)
        return facts

    members_repo.remove_member.side_effect = fake_remove


def test_add_member_tells_the_repository_the_caller_is_an_admin(members_repo):
    members_repo.add_member_by_email.return_value = {
        "actor_is_member": True,
        "added_user_id": BEN_ID,
        "added_name": "Ben",
    }

    response = client_for(ADMIN).post(
        f"{GROUP_URL}/members", json={"email": "ben@example.com"}
    )

    assert response.status_code == 200
    members_repo.add_member_by_email.assert_called_once_with(
        GROUP_ID, ADMIN.user_id, "ben@example.com", True
    )


def test_adding_an_admins_email_is_refused(members_repo):
    response = client_for(ME).post(
        f"{GROUP_URL}/members", json={"email": "BOSS@example.com"}
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ADMIN_CANNOT_JOIN"
    members_repo.add_member_by_email.assert_not_called()


def test_admin_removes_a_member_without_being_the_creator(members_repo):
    run_removal(members_repo, member_facts())

    response = client_for(ADMIN).delete(f"{GROUP_URL}/members/{BEN_ID}")

    assert response.status_code == 200
    assert members_repo.remove_member.call_args.args[-1] is True


def test_a_non_creator_member_cannot_remove_a_member(members_repo):
    run_removal(members_repo, member_facts())
    other = CurrentUser(user_id=CAL_ID, email="cal@example.com", name="Cal")

    response = client_for(other).delete(f"{GROUP_URL}/members/{BEN_ID}")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_GROUP_CREATOR"


def test_even_an_admin_cannot_remove_the_group_creator(members_repo):
    run_removal(members_repo, member_facts())

    response = client_for(ADMIN).delete(f"{GROUP_URL}/members/{ME.user_id}")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "CANNOT_REMOVE_CREATOR"


@pytest.fixture
def group_repo(mocker):
    return mocker.patch("handler.groups_handler.groups_repository")


def group_row() -> dict:
    return {
        "id": GROUP_ID,
        "name": "Trip",
        "created_by": ME.user_id,
        "currency": "PHP",
        "version": 0,
        "created_at": NOW,
    }


def test_admin_deletes_a_group_they_did_not_create(group_repo):
    facts = {"created_by": ME.user_id, "actor_is_member": True}
    group_repo.delete_group.side_effect = lambda g, a, check, admin: check(
        facts | {"has_open_balance": False}
    )

    response = client_for(ADMIN).delete(GROUP_URL)

    assert response.status_code == 200
    assert group_repo.delete_group.call_args.args[-1] is True


def test_admin_transfers_ownership_without_being_the_creator(group_repo):
    facts = {
        "created_by": ME.user_id,
        "actor_is_member": True,
        "new_owner_is_member": True,
    }

    def transfer(group_id, actor_id, new_owner_id, check, is_admin):
        check(facts)
        return group_row()

    group_repo.transfer_ownership.side_effect = transfer

    response = client_for(ADMIN).post(
        f"{GROUP_URL}/transfer-ownership", json={"new_owner_id": str(BEN_ID)}
    )

    assert response.status_code == 200
    assert group_repo.transfer_ownership.call_args.args[-1] is True


def test_a_non_creator_cannot_delete_the_group(group_repo):
    facts = {"created_by": ME.user_id, "actor_is_member": True}
    group_repo.delete_group.side_effect = lambda g, a, check, admin: check(
        facts | {"has_open_balance": False}
    )
    other = CurrentUser(user_id=CAL_ID, email="cal@example.com", name="Cal")

    response = client_for(other).delete(GROUP_URL)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_CREATOR"
