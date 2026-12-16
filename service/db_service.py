"""Postgres access through a psycopg connection pool (spec 11d).

Opening a connection to Supabase takes over a second, so connections are opened
once (at startup) and reused by every request.
"""

import logging

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from config import settings

logger = logging.getLogger(__name__)

POOL_MIN_SIZE = 1
POOL_MAX_SIZE = 5  # stays well under the Supabase session pooler client limit
POOL_TIMEOUT_SECONDS = 10  # how long a request waits for a free connection
POOL_MAX_LIFETIME_SECONDS = 600  # replace connections regularly

CONNECTION_OPTIONS = {
    "row_factory": dict_row,
    "prepare_threshold": None,  # also works behind a transaction pooler
    "sslmode": "require",  # never send data or the password unencrypted
    # TCP keepalives stop idle connections from being dropped silently
    "keepalives": 1,
    "keepalives_idle": 30,
    "keepalives_interval": 10,
    "keepalives_count": 3,
}

_pool: ConnectionPool | None = None


def open_pool() -> None:
    """Start the pool; connections are made in the background so startup stays fast."""
    global _pool
    if not settings.DATABASE_URL:
        logger.warning("DATABASE_URL is not set; requests that need the database fail")
        return
    _pool = ConnectionPool(
        settings.DATABASE_URL,
        min_size=POOL_MIN_SIZE,
        max_size=POOL_MAX_SIZE,
        timeout=POOL_TIMEOUT_SECONDS,
        max_lifetime=POOL_MAX_LIFETIME_SECONDS,
        kwargs=CONNECTION_OPTIONS,
        open=False,
    )
    _pool.open()


def close_pool() -> None:
    """Close every pooled connection (app shutdown)."""
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


def get_connection():
    """Borrow a pooled connection (rows come back as dicts).

    Use it as `with get_connection() as conn:`; the block commits on success,
    rolls back on error and gives the connection back to the pool.
    """
    if _pool is None:
        raise RuntimeError("The database pool is not open (is DATABASE_URL set?)")
    return _pool.connection()
