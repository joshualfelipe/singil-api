"""The SQL side of deleting a group: lock, check, soft delete; deleted groups stay hidden."""

import pytest

from repository import (
    activity_repository,
    balances_repository,
    groups_repository,
    members_repository,
    profiles_repository,
)
from tests.factories import GROUP_ID, ME


class FakeCursor:
    def fetchone(self):
        return {"created_by": ME.user_id, "actor_name": "Ana", "new_owner_name": "Ben"}


class FakeConnection:
    def __init__(self):
        self.statements = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.statements.append(sql.strip().split("\n")[0][:30])
        return FakeCursor()


def test_delete_locks_the_group_checks_then_soft_deletes(monkeypatch):
    conn = FakeConnection()
    monkeypatch.setattr(groups_repository.db_service, "get_connection", lambda: conn)

    groups_repository.delete_group(GROUP_ID, ME.user_id, lambda facts: None)

    assert [s.split()[0] for s in conn.statements] == ["select", "select", "update"]
    assert conn.statements[0].startswith("select 1 from groups")


def test_transfer_locks_the_group_checks_updates_then_logs(monkeypatch):
    conn = FakeConnection()
    monkeypatch.setattr(groups_repository.db_service, "get_connection", lambda: conn)
    monkeypatch.setattr(
        activity_repository, "log_activity", lambda *args: conn.execute("insert log")
    )

    groups_repository.transfer_ownership(
        GROUP_ID, ME.user_id, GROUP_ID, lambda facts: None
    )

    assert [s.split()[0] for s in conn.statements] == [
        "select",
        "select",
        "update",
        "insert",
    ]


def test_a_failed_check_leaves_the_group_untouched(monkeypatch):
    conn = FakeConnection()
    monkeypatch.setattr(groups_repository.db_service, "get_connection", lambda: conn)

    def refuse(facts):
        raise ValueError("blocked")

    with pytest.raises(ValueError):
        groups_repository.delete_group(GROUP_ID, ME.user_id, refuse)

    assert not any(s.startswith("update") for s in conn.statements)


@pytest.mark.parametrize(
    "sql",
    [
        groups_repository.RENAME_GROUP_SQL,
        groups_repository.DELETE_FACTS_SQL,
        profiles_repository.GET_ME_SQL,
        activity_repository.LIST_ACTIVITY_SQL,
        balances_repository.HISTORY_PAGE_SQL,
        members_repository.ADD_MEMBER_SQL,
        members_repository.REMOVAL_FACTS_SQL,
    ],
)
def test_membership_checks_ignore_deleted_groups(sql):
    assert "deleted_at is null" in sql
