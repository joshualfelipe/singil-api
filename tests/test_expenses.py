from datetime import date, datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from controller.auth_controller import get_current_user
from main import app
from tests.factories import BEN_ID, GROUP_ID, ME, overview_row

URL = f"/api/v1/groups/{GROUP_ID}/expenses"
EXPENSE_ID = uuid4()


def expense_body(**overrides) -> dict:
    body = {
        "description": "Dinner",
        "amount_centavos": 10_001,
        "paid_by": str(ME.user_id),
        "expense_date": "2026-12-16",
        "split_type": "equal",
        "participants": [{"user_id": str(ME.user_id)}, {"user_id": str(BEN_ID)}],
    }
    return body | overrides


def stored_expense(shares) -> dict:
    return {
        "id": EXPENSE_ID,
        "group_id": GROUP_ID,
        "description": "Dinner",
        "amount_centavos": 10_001,
        "paid_by": ME.user_id,
        "expense_date": date(2026, 12, 16),
        "split_type": "equal",
        "note": None,
        "created_by": ME.user_id,
        "created_at": datetime(2026, 12, 16, tzinfo=timezone.utc),
        "updated_at": datetime(2026, 12, 16, tzinfo=timezone.utc),
        "splits": [{"user_id": u, "share_centavos": s} for u, s in shares.items()],
    }


@pytest.fixture
def client():
    app.dependency_overrides[get_current_user] = lambda: ME
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def groups_repo(mocker):
    repo = mocker.patch("handler.groups_handler.groups_repository")
    repo.get_member_ids.return_value = {ME.user_id, BEN_ID}
    return repo


@pytest.fixture
def expenses_repo(mocker):
    repo = mocker.patch("handler.expenses_handler.expenses_repository")
    repo.insert_expense.side_effect = lambda group_id, data, shares: stored_expense(
        shares
    )
    return repo


@pytest.fixture(autouse=True)
def overview(mocker):
    repo = mocker.patch("handler.groups_handler.balances_repository")
    repo.get_group_overview.return_value = overview_row()
    return repo


def test_create_expense_stores_the_converted_split_and_returns_the_overview(
    client, groups_repo, expenses_repo, overview
):
    response = client.post(URL, json=expense_body())

    body = response.json()
    assert response.status_code == 201
    assert body["item"]["description"] == "Dinner"
    assert {s["user_id"]: s["share_centavos"] for s in body["item"]["splits"]} == {
        str(ME.user_id): 5_001,
        str(BEN_ID): 5_000,
    }
    assert body["overview"]["group"]["name"] == "Trip"
    group_id, data, shares = expenses_repo.insert_expense.call_args.args
    assert group_id == GROUP_ID
    assert data["created_by"] == ME.user_id
    assert shares == {ME.user_id: 5_001, BEN_ID: 5_000}
    overview.get_group_overview.assert_called_once_with(GROUP_ID, ME.user_id)


def test_create_expense_defaults_the_date_to_today_in_manila(
    client, groups_repo, expenses_repo, mocker
):
    # 16:30 UTC is already the next day in Manila (UTC+8)
    now_utc = datetime(2026, 12, 16, 16, 30, tzinfo=timezone.utc)
    clock = mocker.patch("handler.expenses_handler.datetime")
    clock.now.side_effect = lambda tz: now_utc.astimezone(tz)
    body = expense_body()
    del body["expense_date"]

    client.post(URL, json=body)

    data = expenses_repo.insert_expense.call_args.args[1]
    assert data["expense_date"] == date(2026, 12, 17)


def test_create_expense_trims_the_note_and_drops_a_blank_one(
    client, groups_repo, expenses_repo
):
    client.post(URL, json=expense_body(note="  split with Ben  "))
    client.post(URL, json=expense_body(note="   "))

    notes = [
        call.args[1]["note"] for call in expenses_repo.insert_expense.call_args_list
    ]
    assert notes == ["split with Ben", None]


def test_create_expense_is_forbidden_for_non_members(
    client, groups_repo, expenses_repo
):
    groups_repo.get_member_ids.return_value = {BEN_ID}

    response = client.post(URL, json=expense_body())

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_A_MEMBER"
    expenses_repo.insert_expense.assert_not_called()


@pytest.mark.parametrize(
    "overrides",
    [
        {"paid_by": str(uuid4())},
        {"participants": [{"user_id": str(ME.user_id)}, {"user_id": str(uuid4())}]},
    ],
)
def test_create_expense_needs_payer_and_participants_in_the_group(
    client, groups_repo, expenses_repo, overrides
):
    response = client.post(URL, json=expense_body(**overrides))

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "MEMBER_NOT_IN_GROUP"
    expenses_repo.insert_expense.assert_not_called()


def test_create_expense_rejects_a_split_that_does_not_add_up(
    client, groups_repo, expenses_repo
):
    body = expense_body(
        split_type="exact",
        participants=[
            {"user_id": str(ME.user_id), "value": 6_000},
            {"user_id": str(BEN_ID), "value": 3_000},
        ],
    )

    response = client.post(URL, json=body)

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "SPLIT_SUM_MISMATCH"
    assert error["message"] == "The split must add up to ₱100.01"
    expenses_repo.insert_expense.assert_not_called()


@pytest.mark.parametrize(
    "overrides",
    [
        {"amount_centavos": 0},
        {"amount_centavos": 1_000_000_001},
        {"description": "   "},
        {"description": "x" * 201},
        {"note": "x" * 501},
        {"participants": []},
        {"split_type": "random"},
    ],
)
def test_create_expense_rejects_invalid_input(
    client, groups_repo, expenses_repo, overrides
):
    response = client.post(URL, json=expense_body(**overrides))

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    expenses_repo.insert_expense.assert_not_called()


def test_create_expense_requires_a_token():
    response = TestClient(app).post(URL, json=expense_body())

    assert response.status_code == 401


def test_insert_expense_logs_an_expense_created_entry(mocker):
    from repository import expenses_repository

    conn = mocker.MagicMock()
    conn.execute.return_value.fetchone.return_value = {"id": EXPENSE_ID}
    borrow = mocker.patch("repository.expenses_repository.db_service.get_connection")
    borrow.return_value.__enter__.return_value = conn
    log = mocker.patch(
        "repository.expenses_repository.activity_repository.log_activity"
    )
    data = {"created_by": ME.user_id}

    expenses_repository.insert_expense(GROUP_ID, data, {ME.user_id: 100})

    group_id, actor, action, entity_id, before, after = log.call_args.args[1:]
    assert (group_id, actor, action, entity_id) == (
        GROUP_ID,
        ME.user_id,
        "expense.created",
        EXPENSE_ID,
    )
    assert before is None
    assert after["splits"] == [{"user_id": ME.user_id, "share_centavos": 100}]


def loaded_expense(**overrides) -> dict:
    expense = stored_expense({ME.user_id: 5_001, BEN_ID: 5_000}) | {
        "deleted_at": None,
        "involved": True,
    }
    return expense | overrides


def test_get_expense_returns_it_with_its_splits(client, expenses_repo):
    expenses_repo.get_expense.return_value = loaded_expense()

    response = client.get(f"/api/v1/expenses/{EXPENSE_ID}")

    body = response.json()
    assert response.status_code == 200
    assert body["description"] == "Dinner"
    assert len(body["splits"]) == 2
    expenses_repo.get_expense.assert_called_once_with(EXPENSE_ID, ME.user_id)


def test_get_expense_is_403_when_the_caller_is_not_involved(client, expenses_repo):
    expenses_repo.get_expense.return_value = loaded_expense(involved=False)

    response = client.get(f"/api/v1/expenses/{EXPENSE_ID}")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_INVOLVED"


def test_get_expense_is_404_when_it_does_not_exist(client, expenses_repo):
    expenses_repo.get_expense.return_value = None

    response = client.get(f"/api/v1/expenses/{EXPENSE_ID}")

    assert response.status_code == 404


def test_get_expense_is_404_when_it_was_deleted(client, expenses_repo):
    deleted_at = datetime(2026, 12, 17, tzinfo=timezone.utc)
    expenses_repo.get_expense.return_value = loaded_expense(deleted_at=deleted_at)

    response = client.get(f"/api/v1/expenses/{EXPENSE_ID}")

    assert response.status_code == 404


def test_get_expense_requires_a_token():
    response = TestClient(app).get(f"/api/v1/expenses/{EXPENSE_ID}")

    assert response.status_code == 401
