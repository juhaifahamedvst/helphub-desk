"""Open connections, one pool for each role. A program only gets the role that it needs."""

import atexit
from functools import lru_cache

import psycopg
from psycopg.rows import DictRow, dict_row
from psycopg_pool import ConnectionPool

from desk.settings import settings

Pool = ConnectionPool[psycopg.Connection[DictRow]]


@lru_cache
def pool(role: str) -> Pool:
    one = ConnectionPool(
        settings().database(role),
        connection_class=psycopg.Connection[DictRow],
        kwargs={"row_factory": dict_row},
        min_size=1,
        max_size=5,
        timeout=5,  # seconds. Rather a clear error than a page that hangs
        open=True,
    )
    atexit.register(one.close)
    return one
