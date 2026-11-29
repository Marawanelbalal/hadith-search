"""SQLite access for the application database and the read-only corpus."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator

from core.settings import get_settings


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect() -> sqlite3.Connection:
    """Open the application database (users, sessions, research data, labels)."""
    path = get_settings().app_db_path
    path.parent.mkdir(parents=True, exist_ok=True)
    # Autocommit mode: each statement commits on its own; multi-statement writes use transaction().
    # uri=True so migrations can ATTACH the corpus with a read-only URI.
    conn = sqlite3.connect(path.resolve().as_uri(), uri=True, timeout=5, check_same_thread=False,
                           isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA journal_mode = WAL')
    conn.execute('PRAGMA busy_timeout = 5000')
    conn.execute('PRAGMA foreign_keys = ON')
    conn.execute('PRAGMA synchronous = NORMAL')
    return conn


def connect_corpus() -> sqlite3.Connection:
    """Open the hadith corpus read-only; it is a rebuildable artifact, never written by the app."""
    path = get_settings().corpus_db_path.resolve()
    conn = sqlite3.connect(f'{path.as_uri()}?mode=ro', uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: one application-database connection per request."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Run a block as one write transaction, taking the write lock up front."""
    conn.execute('BEGIN IMMEDIATE')
    try:
        yield conn
    except BaseException:
        conn.execute('ROLLBACK')
        raise
    conn.execute('COMMIT')
