from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from handler import idempotency

USER_ID = uuid4()


@pytest.fixture
def repo(monkeypatch):
    mock = MagicMock()
    monkeypatch.setattr(idempotency, "idempotency_repository", mock)
    return mock


def test_without_a_key_it_just_creates(repo):
    create = MagicMock(return_value={"item": 1})

    assert idempotency.run_once(USER_ID, "create-group", None, create) == {"item": 1}

    repo.find.assert_not_called()
    repo.save.assert_not_called()


def test_a_new_key_creates_and_saves_the_reply(repo):
    repo.find.return_value = None
    create = MagicMock(return_value={"item": 1})

    assert idempotency.run_once(USER_ID, "create-group", "k1", create) == {"item": 1}

    repo.save.assert_called_once_with(USER_ID, "create-group:k1", {"item": 1})


def test_a_used_key_returns_the_saved_reply_without_creating(repo):
    repo.find.return_value = {"item": 1}
    create = MagicMock()

    assert idempotency.run_once(USER_ID, "create-group", "k1", create) == {"item": 1}

    create.assert_not_called()
    repo.save.assert_not_called()


def test_a_failed_create_saves_nothing(repo):
    repo.find.return_value = None
    create = MagicMock(side_effect=RuntimeError("boom"))

    with pytest.raises(RuntimeError):
        idempotency.run_once(USER_ID, "create-group", "k1", create)

    repo.save.assert_not_called()
