import pytest
from psycopg.rows import dict_row

from config import settings
from service import db_service

# Grabbed at import time, before the autouse fixture replaces it
real_get_connection = db_service.get_connection


def test_missing_database_url_raises(monkeypatch):
    monkeypatch.setattr(settings, "DATABASE_URL", "")

    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        real_get_connection()


def test_connects_with_dict_rows(monkeypatch, mocker):
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://example/db")
    connect = mocker.patch("service.db_service.psycopg.connect")

    real_get_connection()

    connect.assert_called_once_with(
        "postgresql://example/db", row_factory=dict_row, prepare_threshold=None
    )


def test_real_database_is_blocked_by_default():
    with pytest.raises(RuntimeError, match="must mock the database"):
        db_service.get_connection()
