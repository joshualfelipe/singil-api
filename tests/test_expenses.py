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
    repo.get_group_overview.side_effect = lambda *args: overview_row()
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
    clock = mocker.patch("service.clock.datetime")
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


SEEN = "2026-12-16T00:00:00+00:00"  # the updated_at stored_expense() has
EDIT_URL = f"/api/v1/expenses/{EXPENSE_ID}"


def edit_body(**overrides) -> dict:
    return expense_body(**({"expected_updated_at": SEEN} | overrides))


@pytest.fixture
def editable(expenses_repo, groups_repo):
    """An expense the caller can edit; the repository applies the edit."""
    expenses_repo.get_expense.return_value = loaded_expense()
    expenses_repo.update_expense.side_effect = (
        lambda expense_id, seen, data, shares, actor, before: stored_expense(shares)
    )
    return expenses_repo


def test_edit_expense_replaces_it_and_returns_item_and_overview(client, editable):
    response = client.patch(EDIT_URL, json=edit_body(amount_centavos=20_000))

    body = response.json()
    assert response.status_code == 200
    assert body["item"]["description"] == "Dinner"
    assert body["overview"]["group"]["name"] == "Trip"
    expense_id, seen, data, shares, actor, before = (
        editable.update_expense.call_args.args
    )
    assert expense_id == EXPENSE_ID
    assert seen == datetime(2026, 12, 16, tzinfo=timezone.utc)
    assert data["amount_centavos"] == 20_000
    assert shares == {ME.user_id: 10_000, BEN_ID: 10_000}
    assert actor == ME.user_id
    assert before["id"] == EXPENSE_ID


def test_edit_keeps_the_existing_date_when_none_is_sent(client, editable):
    body = edit_body()
    del body["expense_date"]

    client.patch(EDIT_URL, json=body)

    assert editable.update_expense.call_args.args[2]["expense_date"] == date(
        2026, 12, 16
    )


def test_edit_is_409_when_the_editor_saw_an_older_version(client, editable):
    stale = "2026-12-15T00:00:00+00:00"

    response = client.patch(EDIT_URL, json=edit_body(expected_updated_at=stale))

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CONFLICT"
    editable.update_expense.assert_not_called()


def test_edit_is_409_when_someone_saves_first(client, editable):
    editable.update_expense.side_effect = None
    editable.update_expense.return_value = None

    response = client.patch(EDIT_URL, json=edit_body())

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CONFLICT"


def test_edit_needs_an_aware_expected_updated_at(client, editable):
    response = client.patch(
        EDIT_URL, json=edit_body(expected_updated_at="2026-12-16T00:00:00")
    )

    assert response.status_code == 422


def test_edit_is_403_when_the_caller_is_not_involved(client, editable):
    editable.get_expense.return_value = loaded_expense(involved=False)

    response = client.patch(EDIT_URL, json=edit_body())

    assert response.status_code == 403
    editable.update_expense.assert_not_called()


def test_edit_is_404_for_a_deleted_expense(client, editable):
    deleted_at = datetime(2026, 12, 17, tzinfo=timezone.utc)
    editable.get_expense.return_value = loaded_expense(deleted_at=deleted_at)

    response = client.patch(EDIT_URL, json=edit_body())

    assert response.status_code == 404


def test_edit_rejects_people_outside_the_group(client, editable):
    stranger = {"user_id": str(uuid4())}

    response = client.patch(
        EDIT_URL, json=edit_body(participants=[{"user_id": str(ME.user_id)}, stranger])
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "MEMBER_NOT_IN_GROUP"


def test_edit_rejects_a_split_that_does_not_add_up(client, editable):
    participants = [
        {"user_id": str(ME.user_id), "value": 1},
        {"user_id": str(BEN_ID), "value": 1},
    ]

    response = client.patch(
        EDIT_URL, json=edit_body(split_type="exact", participants=participants)
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "SPLIT_SUM_MISMATCH"
    editable.update_expense.assert_not_called()


def fake_connection(mocker, fetchone):
    conn = mocker.MagicMock()
    conn.execute.return_value.fetchone.return_value = fetchone
    borrow = mocker.patch("repository.expenses_repository.db_service.get_connection")
    borrow.return_value.__enter__.return_value = conn
    return conn


def test_update_expense_logs_before_and_after(mocker):
    from repository import expenses_repository

    fake_connection(mocker, {"id": EXPENSE_ID, "group_id": GROUP_ID})
    log = mocker.patch(
        "repository.expenses_repository.activity_repository.log_activity"
    )
    before = loaded_expense()
    seen = datetime(2026, 12, 16, tzinfo=timezone.utc)

    updated = expenses_repository.update_expense(
        EXPENSE_ID, seen, {}, {ME.user_id: 100}, ME.user_id, before
    )

    assert updated["splits"] == [{"user_id": ME.user_id, "share_centavos": 100}]
    args = log.call_args.args[1:]
    assert args[:4] == (GROUP_ID, ME.user_id, "expense.updated", EXPENSE_ID)
    assert "involved" not in args[4] and args[4]["description"] == "Dinner"
    assert args[5] == updated


def test_update_expense_changes_nothing_when_it_is_stale(mocker):
    from repository import expenses_repository

    conn = fake_connection(mocker, None)
    log = mocker.patch(
        "repository.expenses_repository.activity_repository.log_activity"
    )

    result = expenses_repository.update_expense(
        EXPENSE_ID, datetime.now(timezone.utc), {}, {}, ME.user_id, loaded_expense()
    )

    assert result is None
    conn.execute.assert_called_once()  # only the conditional update ran
    log.assert_not_called()


def changed_expense(**overrides) -> dict:
    expense = stored_expense({ME.user_id: 5_001, BEN_ID: 5_000})
    expense.pop("splits")
    return expense | overrides


DELETED_AT = datetime(2026, 12, 17, tzinfo=timezone.utc)


def test_delete_expense_soft_deletes_and_returns_item_and_overview(
    client, expenses_repo
):
    expenses_repo.get_expense.return_value = loaded_expense()
    expenses_repo.soft_delete.return_value = changed_expense(deleted_at=DELETED_AT)

    response = client.delete(EDIT_URL)

    body = response.json()
    assert response.status_code == 200
    assert body["item"]["deleted_at"] is not None
    assert len(body["item"]["splits"]) == 2
    assert body["overview"]["group"]["name"] == "Trip"
    args = expenses_repo.soft_delete.call_args.args
    assert args[:2] == (EXPENSE_ID, ME.user_id)
    assert args[2]["id"] == EXPENSE_ID


def test_delete_is_404_when_it_is_already_deleted(client, expenses_repo):
    expenses_repo.get_expense.return_value = loaded_expense(deleted_at=DELETED_AT)

    response = client.delete(EDIT_URL)

    assert response.status_code == 404
    expenses_repo.soft_delete.assert_not_called()


def test_delete_is_404_when_someone_deletes_it_first(client, expenses_repo):
    expenses_repo.get_expense.return_value = loaded_expense()
    expenses_repo.soft_delete.return_value = None

    response = client.delete(EDIT_URL)

    assert response.status_code == 404


def test_delete_is_403_when_the_caller_is_not_involved(client, expenses_repo):
    expenses_repo.get_expense.return_value = loaded_expense(involved=False)

    response = client.delete(EDIT_URL)

    assert response.status_code == 403
    expenses_repo.soft_delete.assert_not_called()


def test_restore_undoes_a_delete(client, expenses_repo, groups_repo):
    expenses_repo.get_expense.return_value = loaded_expense(deleted_at=DELETED_AT)
    expenses_repo.restore.return_value = changed_expense()

    response = client.post(f"{EDIT_URL}/restore")

    body = response.json()
    assert response.status_code == 200
    assert body["item"]["deleted_at"] is None
    assert len(body["item"]["splits"]) == 2
    assert expenses_repo.restore.call_args.args[:2] == (EXPENSE_ID, ME.user_id)


def test_restore_is_409_when_the_expense_is_not_deleted(client, expenses_repo):
    expenses_repo.get_expense.return_value = loaded_expense()

    response = client.post(f"{EDIT_URL}/restore")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "NOT_DELETED"
    expenses_repo.restore.assert_not_called()


def test_restore_is_403_when_the_caller_is_not_involved(client, expenses_repo):
    expenses_repo.get_expense.return_value = loaded_expense(
        involved=False, deleted_at=DELETED_AT
    )

    response = client.post(f"{EDIT_URL}/restore")

    assert response.status_code == 403


def test_restore_is_400_when_someone_on_the_expense_has_left(
    client, expenses_repo, groups_repo
):
    expenses_repo.get_expense.return_value = loaded_expense(deleted_at=DELETED_AT)
    groups_repo.get_member_ids.return_value = {ME.user_id}

    response = client.post(f"{EDIT_URL}/restore")

    error = response.json()["error"]
    assert response.status_code == 400
    assert error["code"] == "MEMBER_NOT_IN_GROUP"
    assert "left the group" in error["message"]
    expenses_repo.restore.assert_not_called()


def test_restore_is_400_when_the_payer_has_left(client, expenses_repo, groups_repo):
    expenses_repo.get_expense.return_value = loaded_expense(
        deleted_at=DELETED_AT, paid_by=BEN_ID
    )
    groups_repo.get_member_ids.return_value = {ME.user_id}

    response = client.post(f"{EDIT_URL}/restore")

    assert response.status_code == 400
    expenses_repo.restore.assert_not_called()


def test_restore_reads_split_ids_that_arrive_as_strings(
    client, expenses_repo, groups_repo
):
    """Splits are jsonb in the database, so their user ids are strings."""
    splits = [
        {"user_id": str(ME.user_id), "share_centavos": 5_001},
        {"user_id": str(BEN_ID), "share_centavos": 5_000},
    ]
    expenses_repo.get_expense.return_value = loaded_expense(
        deleted_at=DELETED_AT, splits=splits
    )
    expenses_repo.restore.return_value = changed_expense()

    response = client.post(f"{EDIT_URL}/restore")

    assert response.status_code == 200


def test_delete_logs_expense_deleted_with_before_and_after(mocker):
    from repository import expenses_repository

    fake_connection(mocker, {"id": EXPENSE_ID, "group_id": GROUP_ID})
    log = mocker.patch(
        "repository.expenses_repository.activity_repository.log_activity"
    )

    expenses_repository.soft_delete(EXPENSE_ID, ME.user_id, loaded_expense())

    args = log.call_args.args[1:]
    assert args[:4] == (GROUP_ID, ME.user_id, "expense.deleted", EXPENSE_ID)
    assert args[4]["description"] == "Dinner" and "involved" not in args[4]


def test_restore_logs_expense_restored(mocker):
    from repository import expenses_repository

    fake_connection(mocker, {"id": EXPENSE_ID, "group_id": GROUP_ID})
    log = mocker.patch(
        "repository.expenses_repository.activity_repository.log_activity"
    )

    expenses_repository.restore(EXPENSE_ID, ME.user_id, loaded_expense())

    assert log.call_args.args[3] == "expense.restored"


def test_delete_changes_nothing_when_already_deleted(mocker):
    from repository import expenses_repository

    fake_connection(mocker, None)
    log = mocker.patch(
        "repository.expenses_repository.activity_repository.log_activity"
    )

    assert expenses_repository.soft_delete(EXPENSE_ID, ME.user_id, {}) is None
    log.assert_not_called()


def test_edit_of_an_expense_that_still_lists_a_person_who_left_is_400(
    client, editable, groups_repo
):
    """Ben was removed after the expense was made; saving it unchanged must say why."""
    groups_repo.get_member_ids.return_value = {ME.user_id}

    response = client.patch(EDIT_URL, json=edit_body())

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "MEMBER_NOT_IN_GROUP"
    assert "member" in error["message"]
    editable.update_expense.assert_not_called()
