"""The SQL side of removing a member: order of statements, abort and activity."""

import pytest
from uuid import uuid4

from repository import members_repository
from tests.factories import BEN_ID, GROUP_ID, ME


class FakeCursor:
    def __init__(self, row):
        self.row = row

    def fetchone(self):
        return self.row


class FakeConnection:
    """Records every statement; returns `facts` for the removal-facts query."""

    def __init__(self, facts):
        self.facts = facts
        self.statements = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.statements.append(sql.strip().split("\n")[0][:30])
        return FakeCursor(self.facts if "net_centavos" in sql else None)


@pytest.fixture
def connection(monkeypatch):
    conn = FakeConnection({"target_name": "Ben", "net_centavos": 0})
    monkeypatch.setattr(members_repository.db_service, "get_connection", lambda: conn)
    return conn


def test_remove_locks_the_group_checks_deletes_and_logs(connection):
    members_repository.remove_member(GROUP_ID, ME.user_id, BEN_ID, lambda facts: None)

    kinds = [s.split()[0] for s in connection.statements]
    assert kinds == ["select", "select", "delete", "insert"]
    assert connection.statements[0].startswith("select 1 from groups")


def test_a_failed_check_stops_before_the_delete(connection):
    def refuse(facts):
        raise ValueError("no")

    with pytest.raises(ValueError):
        members_repository.remove_member(GROUP_ID, ME.user_id, uuid4(), refuse)

    assert [s.split()[0] for s in connection.statements] == ["select", "select"]


def test_leaving_locks_checks_deletes_and_logs_member_left(connection, mocker):
    log = mocker.patch("repository.members_repository.activity_repository.log_activity")

    members_repository.leave_group(GROUP_ID, ME.user_id, lambda facts: None)

    kinds = [s.split()[0] for s in connection.statements]
    assert kinds == ["select", "select", "delete"]
    args = log.call_args.args[1:]
    assert args[:4] == (GROUP_ID, ME.user_id, "member.left", ME.user_id)


def test_removing_logs_member_removed(connection, mocker):
    log = mocker.patch("repository.members_repository.activity_repository.log_activity")

    members_repository.remove_member(GROUP_ID, ME.user_id, BEN_ID, lambda facts: None)

    assert log.call_args.args[3] == "member.removed"
    assert log.call_args.args[4] == BEN_ID
