from uuid import uuid4

import pytest

from repository import profiles_repository


@pytest.fixture
def connection(mocker):
    """A fake pooled connection; counts how often it is borrowed and used."""
    conn = mocker.MagicMock()
    conn.execute.return_value.fetchone.return_value = {"id": "row"}
    borrow = mocker.patch("repository.profiles_repository.db_service.get_connection")
    borrow.return_value.__enter__.return_value = conn
    return borrow, conn


def test_get_me_uses_one_connection_and_one_query(connection):
    borrow, conn = connection

    row = profiles_repository.get_me(uuid4(), "Ana", "ana@example.com", None)

    assert row == {"id": "row"}
    borrow.assert_called_once_with()
    conn.execute.assert_called_once()


def test_get_or_create_profile_uses_one_connection_and_one_query(connection):
    borrow, conn = connection

    profiles_repository.get_or_create_profile(uuid4(), "Ana", "ana@example.com", None)

    borrow.assert_called_once_with()
    conn.execute.assert_called_once()
