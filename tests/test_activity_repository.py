import json
from datetime import date, datetime, timezone
from uuid import uuid4

from repository import activity_repository


def test_log_activity_inserts_one_row_on_the_callers_connection(mocker):
    conn = mocker.MagicMock()
    group_id, actor, entity_id = uuid4(), uuid4(), uuid4()

    activity_repository.log_activity(
        conn, group_id, actor, "group.renamed", entity_id, {"name": "A"}, {"name": "B"}
    )

    conn.execute.assert_called_once()
    sql, params = conn.execute.call_args.args
    assert "insert into activity_log" in sql
    assert params[:4] == (group_id, actor, "group.renamed", entity_id)
    assert params[4].obj == {"name": "A"}
    assert params[5].obj == {"name": "B"}


def test_log_activity_stores_missing_before_and_after_as_null(mocker):
    conn = mocker.MagicMock()

    activity_repository.log_activity(
        conn, uuid4(), uuid4(), "expense.created", uuid4(), None, None
    )

    params = conn.execute.call_args.args[1]
    assert params[4] is None and params[5] is None


def test_snapshots_with_uuids_dates_and_datetimes_serialize_to_json():
    snapshot = {
        "id": uuid4(),
        "expense_date": date(2026, 12, 16),
        "updated_at": datetime(2026, 12, 16, tzinfo=timezone.utc),
    }

    jsonb = activity_repository._json(snapshot)

    stored = json.loads(jsonb.dumps(jsonb.obj))
    assert stored["id"] == str(snapshot["id"])
    assert stored["expense_date"] == "2026-12-16"
