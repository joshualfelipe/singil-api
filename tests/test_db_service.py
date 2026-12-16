import pytest
from psycopg.rows import dict_row

from config import settings
from service import db_service

# Grabbed at import time, before the autouse fixture replaces it
real_get_connection = db_service.get_connection


@pytest.fixture(autouse=True)
def fresh_pool_state(monkeypatch):
    monkeypatch.setattr(db_service, "_pool", None)


def test_get_connection_without_an_open_pool_raises():
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        real_get_connection()


def test_open_pool_without_database_url_leaves_the_pool_closed(monkeypatch, mocker):
    monkeypatch.setattr(settings, "DATABASE_URL", "")
    pool_class = mocker.patch("service.db_service.ConnectionPool")

    db_service.open_pool()

    pool_class.assert_not_called()
    with pytest.raises(RuntimeError):
        real_get_connection()


def test_open_pool_connects_with_dict_rows(monkeypatch, mocker):
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://example/db")
    pool_class = mocker.patch("service.db_service.ConnectionPool")

    db_service.open_pool()

    args, kwargs = pool_class.call_args
    assert args == ("postgresql://example/db",)
    assert kwargs["kwargs"]["row_factory"] is dict_row
    assert kwargs["min_size"] <= kwargs["max_size"]
    pool_class.return_value.open.assert_called_once_with()


def test_get_connection_borrows_from_the_pool(monkeypatch, mocker):
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://example/db")
    pool = mocker.patch("service.db_service.ConnectionPool").return_value
    db_service.open_pool()

    connection = real_get_connection()

    assert connection is pool.connection.return_value


def test_close_pool_closes_it_and_forgets_it(monkeypatch, mocker):
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://example/db")
    pool = mocker.patch("service.db_service.ConnectionPool").return_value
    db_service.open_pool()

    db_service.close_pool()

    pool.close.assert_called_once_with()
    with pytest.raises(RuntimeError):
        real_get_connection()


def test_real_database_is_blocked_by_default():
    with pytest.raises(RuntimeError, match="must mock the database"):
        db_service.get_connection()
