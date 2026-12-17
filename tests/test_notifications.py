from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from controller.auth_controller import get_current_user
from main import app
from repository import notifications_repository
from repository.notifications_repository import NOTIFICATION_PAGE_SIZE, describe
from tests.factories import BEN_ID, GROUP_ID, ME, NOW

ACTOR, OTHER = uuid4(), uuid4()


def test_a_new_expense_tells_the_payer_and_everyone_in_the_split():
    after = {
        "description": "Dinner",
        "amount_centavos": 9000,
        "paid_by": ACTOR,
        "splits": [{"user_id": OTHER}, {"user_id": BEN_ID}],
    }

    kind, people, data = describe("expense.created", ACTOR, uuid4(), None, after)

    assert kind == "expense_added"
    assert people == {ACTOR, OTHER, BEN_ID}
    assert data == {"title": "Dinner", "amount_centavos": 9000}


def test_a_payment_tells_both_people_and_an_undo_uses_the_old_snapshot():
    payment = {"from_user": ACTOR, "to_user": OTHER, "amount_centavos": 500}

    recorded = describe("settlement.created", ACTOR, uuid4(), None, payment)
    undone = describe("settlement.deleted", ACTOR, uuid4(), payment, None)

    assert recorded == ("payment_recorded", {ACTOR, OTHER}, {"amount_centavos": 500})
    assert undone == ("payment_undone", {ACTOR, OTHER}, {"amount_centavos": 500})


def test_joining_yourself_tells_the_owner_and_being_added_tells_you():
    joined = describe("member.added", ACTOR, ACTOR, None, {})
    added = describe("member.added", ACTOR, OTHER, None, {})

    assert joined == ("member_joined", set(), {})
    assert added == ("member_added", {OTHER}, {})


def test_a_new_owner_is_told_and_other_actions_tell_nobody():
    assert describe("group.owner_changed", ACTOR, OTHER, {}, {}) == (
        "ownership_transferred",
        {OTHER},
        {},
    )
    assert describe("group.renamed", ACTOR, GROUP_ID, {}, {}) is None
    assert describe("expense.deleted", ACTOR, uuid4(), {}, None) is None


def test_add_for_activity_does_nothing_for_an_action_nobody_hears_about(mocker):
    conn = mocker.MagicMock()

    notifications_repository.add_for_activity(
        conn, GROUP_ID, ACTOR, "group.renamed", GROUP_ID, None, None
    )

    conn.execute.assert_not_called()


def test_add_for_activity_inserts_on_the_callers_connection(mocker):
    conn = mocker.MagicMock()

    notifications_repository.add_for_activity(
        conn, GROUP_ID, ACTOR, "member.added", ACTOR, None, {}
    )

    sql, params = conn.execute.call_args.args
    assert "insert into notifications" in sql
    assert params["type"] == "member_joined" and params["to_owner"] is True


@pytest.fixture
def client():
    app.dependency_overrides[get_current_user] = lambda: ME
    yield TestClient(app)
    app.dependency_overrides.clear()


def notification(notification_id: int) -> dict:
    return {
        "id": notification_id,
        "type": "expense_added",
        "group_id": str(GROUP_ID),
        "actor_id": str(BEN_ID),
        "data": {"title": "Dinner", "group_name": "Trip", "actor_name": "Ben"},
        "created_at": NOW,
        "read_at": None,
    }


def test_the_list_returns_a_page_and_a_cursor_when_more_follow(client, mocker):
    ids = range(100, 100 - NOTIFICATION_PAGE_SIZE - 1, -1)
    mocker.patch.object(
        notifications_repository,
        "list_notifications",
        return_value={"items": [notification(i) for i in ids], "unread_count": 3},
    )

    body = client.get("/api/v1/me/notifications").json()

    assert len(body["items"]) == NOTIFICATION_PAGE_SIZE
    assert body["next_cursor"] is not None
    assert body["unread_count"] == 3


def test_the_last_page_has_no_cursor(client, mocker):
    mocker.patch.object(
        notifications_repository,
        "list_notifications",
        return_value={"items": [notification(7)], "unread_count": 0},
    )

    assert client.get("/api/v1/me/notifications").json()["next_cursor"] is None


def test_an_invalid_cursor_is_rejected(client):
    response = client.get("/api/v1/me/notifications?cursor=nonsense")

    assert response.status_code == 400


def test_unread_count(client, mocker):
    mocker.patch.object(notifications_repository, "unread_count", return_value=4)

    assert client.get("/api/v1/me/notifications/unread-count").json() == {
        "unread_count": 4
    }


def test_mark_read_with_ids_and_without(client, mocker):
    mark = mocker.patch.object(notifications_repository, "mark_read", return_value=0)

    client.post("/api/v1/me/notifications/read", json={"ids": [1, 2]})
    client.post("/api/v1/me/notifications/read")

    assert mark.call_args_list[0].args == (ME.user_id, [1, 2])
    assert mark.call_args_list[1].args == (ME.user_id, None)
