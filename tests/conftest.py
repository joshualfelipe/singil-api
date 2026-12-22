import pytest

from config import settings
from service import db_service


@pytest.fixture(autouse=True)
def block_real_database(monkeypatch):
    """Safety net: a test that forgets to mock the database must fail, not connect."""

    def refuse():
        raise RuntimeError("Tests must mock the database, not connect to it")

    monkeypatch.setattr(db_service, "get_connection", refuse)


@pytest.fixture(autouse=True)
def no_admins_by_default(monkeypatch):
    """A local .env may list admin emails; tests start with none."""
    monkeypatch.setattr(settings, "ADMIN_EMAILS", "")
