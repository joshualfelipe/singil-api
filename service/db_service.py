"""Postgres access through psycopg (spec 11d)."""

import psycopg
from psycopg.rows import dict_row

from config import settings


def get_connection() -> psycopg.Connection:
    """Open a connection to settings.DATABASE_URL (Supabase session pooler).

    Use it as `with get_connection() as conn:`; the block commits on success,
    rolls back on error and closes the connection. Rows come back as dicts.
    """
    if not settings.DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not set")
    # prepare_threshold=None also works behind a transaction pooler
    return psycopg.connect(
        settings.DATABASE_URL, row_factory=dict_row, prepare_threshold=None
    )
