"""Connection and transaction handling for the two supported storage options."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SQLITE_FILE = ROOT / "data" / "campus.sqlite3"
PG_URL = os.environ.get("CAMPUS_DATABASE_URL")
INTEGRITY_ERRORS = (sqlite3.IntegrityError,)
if PG_URL:
    import psycopg
    from psycopg.rows import dict_row
    INTEGRITY_ERRORS += (psycopg.IntegrityError,)


class Database:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, sql, params=()):
        if PG_URL:
            sql = sql.replace("?", "%s")
        return self.connection.execute(sql, params)

    def one(self, sql, params=()):
        return self.execute(sql, params).fetchone()

    def all(self, sql, params=()):
        return self.execute(sql, params).fetchall()


@contextmanager
def transaction(write=False):
    if PG_URL:
        connection = psycopg.connect(PG_URL, row_factory=dict_row)
    else:
        # mode=rw prevents a mistyped or missing path from creating an empty database.
        connection = sqlite3.connect(SQLITE_FILE.as_uri() + "?mode=rw", uri=True, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
    try:
        if write and not PG_URL:
            connection.execute("BEGIN IMMEDIATE")
        yield Database(connection)
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()
