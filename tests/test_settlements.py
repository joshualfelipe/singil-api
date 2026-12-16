from datetime import date, datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from controller.auth_controller import get_current_user
from main import app
from tests.factories import BEN_ID, GROUP_ID, ME, overview_row

URL = f"/api/v1/groups/{GROUP_ID}/settlements"
SETTLEMENT_ID = uuid4()
NOW = datetime(2026, 12, 16, tzinfo=timezone.utc)


def stored_settlement(**overrides) -> dict:
    row = {
        "id": SETTLEMENT_ID,
        "group_id": GROUP_ID,
        "from_user": BEN_ID,
        "to_user": ME.user_id,
        "amount_centavos": 5_000,
        "settled_on": date(2026, 12, 16),
        "created_by": BEN_ID,
        "created_at": NOW,
        "deleted_at": None,
    }
    return row | overrides


def body(**overrides) -> dict:
    payload = {
        "from_user": str(BEN_ID),
        "to_user": str(ME.user_id),
        "amount_centavos": 5_000,
    }
    return payload | overrides


@pytest.fixture
def client():
    app.dependency_overrides[get_current_user] = lambda: ME
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def overview(mocker):
    repo = mocker.patch("handler.groups_handler.balances_repository")
    repo.get_group_overview.side_effect = lambda *args: overview_row()
    return repo


@pytest.fixture
def groups_repo(mocker):
    repo = mocker.patch("handler.groups_handler.groups_repository")
    repo.get_member_ids.return_value = {ME.user_id, BEN_ID}
    return repo


@pytest.fixture
def repo(mocker):
    repo = mocker.patch("handler.settlements_handler.settlements_repository")
    repo.insert_settlement.side_effect = lambda group_id, data: stored_settlement(
        **data
    )
    return repo


def test_create_settlement_stores_it_and_returns_the_overview(
    client, groups_repo, repo
):
    response = client.post(URL, json=body(settled_on="2026-12-15"))

    assert response.status_code == 201
    assert response.json()["item"]["amount_centavos"] == 5_000
    assert response.json()["overview"]["group"]["name"] == "Trip"
    group_id, data = repo.insert_settlement.call_args.args
    assert group_id == GROUP_ID
    assert data == {
        "from_user": BEN_ID,
        "to_user": ME.user_id,
        "amount_centavos": 5_000,
        "settled_on": date(2026, 12, 15),
        "created_by": ME.user_id,
    }


def test_the_date_defaults_to_today_in_manila(client, groups_repo, repo, mocker):
    # 16:30 UTC is already the next day in Manila (UTC+8)
    now_utc = datetime(2026, 12, 16, 16, 30, tzinfo=timezone.utc)
    clock = mocker.patch("service.clock.datetime")
    clock.now.side_effect = lambda tz: now_utc.astimezone(tz)

    client.post(URL, json=body())

    assert repo.insert_settlement.call_args.args[1]["settled_on"] == date(2026, 12, 17)


def test_non_member_is_forbidden(client, groups_repo, repo):
    groups_repo.get_member_ids.return_value = {BEN_ID}

    response = client.post(URL, json=body())

    assert response.status_code == 403
    repo.insert_settlement.assert_not_called()


def test_paying_yourself_is_400(client, groups_repo, repo):
    response = client.post(URL, json=body(from_user=str(ME.user_id)))

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "SAME_PERSON"


def test_someone_outside_the_group_is_400(client, groups_repo, repo):
    response = client.post(URL, json=body(from_user=str(uuid4())))

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "MEMBER_NOT_IN_GROUP"


def test_you_cannot_record_a_payment_between_two_other_people(
    client, groups_repo, repo
):
    cal = uuid4()
    groups_repo.get_member_ids.return_value = {ME.user_id, BEN_ID, cal}

    response = client.post(URL, json=body(to_user=str(cal)))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_INVOLVED"
    repo.insert_settlement.assert_not_called()


@pytest.mark.parametrize("amount", [0, -5, 1_000_000_001])
def test_amount_must_be_positive_and_within_the_limit(
    client, groups_repo, repo, amount
):
    response = client.post(URL, json=body(amount_centavos=amount))

    assert response.status_code == 422
    repo.insert_settlement.assert_not_called()


def test_undo_soft_deletes_and_returns_the_overview(client, repo):
    repo.get_settlement.return_value = stored_settlement()
    repo.soft_delete.return_value = stored_settlement(deleted_at=NOW)

    response = client.delete(f"/api/v1/settlements/{SETTLEMENT_ID}")

    assert response.status_code == 200
    assert response.json()["item"]["deleted_at"] is not None
    assert response.json()["overview"]["group"]["name"] == "Trip"
    repo.soft_delete.assert_called_once_with(
        SETTLEMENT_ID, ME.user_id, stored_settlement()
    )


def test_undo_of_someone_elses_payment_is_forbidden(client, repo):
    repo.get_settlement.return_value = stored_settlement(
        from_user=uuid4(), to_user=BEN_ID
    )

    response = client.delete(f"/api/v1/settlements/{SETTLEMENT_ID}")

    assert response.status_code == 403
    repo.soft_delete.assert_not_called()


@pytest.mark.parametrize("row", [None, stored_settlement(deleted_at=NOW)])
def test_undo_of_a_missing_or_already_undone_payment_is_404(client, repo, row):
    repo.get_settlement.return_value = row

    response = client.delete(f"/api/v1/settlements/{SETTLEMENT_ID}")

    assert response.status_code == 404
    repo.soft_delete.assert_not_called()


def settle_all_body(**overrides) -> dict:
    payload = {
        "with_user": str(BEN_ID),
        "settle_all": True,
        "expected_amount_centavos": 5_000,
    }
    return payload | overrides


def test_settle_all_settles_the_balance_the_client_expects(client, groups_repo, repo):
    repo.settle_all.return_value = stored_settlement()

    response = client.post(URL, json=settle_all_body())

    assert response.status_code == 201
    assert response.json()["item"]["amount_centavos"] == 5_000
    group_id, me, other, expected, settled_on = repo.settle_all.call_args.args
    assert (group_id, me, other, expected) == (GROUP_ID, ME.user_id, BEN_ID, 5_000)
    assert isinstance(settled_on, date)
    repo.insert_settlement.assert_not_called()


def test_settle_all_is_409_when_the_balance_changed(client, groups_repo, repo):
    repo.settle_all.return_value = None
    repo.get_pairwise_balance.return_value = 7_500

    response = client.post(URL, json=settle_all_body())

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "BALANCE_CHANGED"


def test_settle_all_is_422_when_there_is_nothing_to_settle(client, groups_repo, repo):
    repo.settle_all.return_value = None
    repo.get_pairwise_balance.return_value = 0

    response = client.post(URL, json=settle_all_body(expected_amount_centavos=0))

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "NOTHING_TO_SETTLE"


def test_settle_all_with_yourself_is_400(client, groups_repo, repo):
    response = client.post(URL, json=settle_all_body(with_user=str(ME.user_id)))

    assert response.status_code == 400
    repo.settle_all.assert_not_called()


def test_settle_all_with_someone_outside_the_group_is_400(client, groups_repo, repo):
    response = client.post(URL, json=settle_all_body(with_user=str(uuid4())))

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "MEMBER_NOT_IN_GROUP"


def test_settle_all_by_a_non_member_is_forbidden(client, groups_repo, repo):
    groups_repo.get_member_ids.return_value = {BEN_ID}

    response = client.post(URL, json=settle_all_body())

    assert response.status_code == 403
    repo.settle_all.assert_not_called()


def test_settle_all_must_be_true(client, groups_repo, repo):
    response = client.post(URL, json=settle_all_body(settle_all=False))

    assert response.status_code == 422
    repo.settle_all.assert_not_called()
