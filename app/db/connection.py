import os
from functools import lru_cache

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


@lru_cache(maxsize=1)
def pool(dsn, size):
    return ConnectionPool(
        dsn, kwargs={"row_factory": dict_row, "connect_timeout": 5},
        min_size=min(2, size), max_size=size, timeout=3, max_waiting=128, open=True,
        name="nearcollab",
    )


def connect():
    dsn = os.getenv("DATABASE_URL", "")
    size = int(os.getenv("DB_POOL_MAX_SIZE", "0"))
    if size > 0:
        return pool(dsn, size).connection()
    return psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5)
