"""The current date in the app time zone (D25)."""

from datetime import date, datetime

from config import settings


def today() -> date:
    """Today on the Manila calendar, not the server's or the browser's."""
    return datetime.now(settings.timezone).date()
