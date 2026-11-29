"""Append-only schema migrations for the application database.

Files in core/migrations are applied in name order, each in its own transaction:
``NNNN_name.sql`` runs as a script; ``NNNN_name.py`` defines ``upgrade(conn, corpus_attached)``
and may read the corpus database, attached read-only as schema ``corpus``.
Applied versions are recorded in ``schema_migrations``. Never edit an applied file; add a new one.
"""
import importlib.util
import logging
import sqlite3
from pathlib import Path

from core.db import connect, now_iso
from core.settings import get_settings

MIGRATIONS_DIR = Path(__file__).with_name('migrations')
log = logging.getLogger(__name__)


def pending(conn: sqlite3.Connection) -> list[Path]:
    conn.execute('CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)')
    applied = {row[0] for row in conn.execute('SELECT version FROM schema_migrations')}
    files = sorted(p for p in MIGRATIONS_DIR.iterdir() if p.suffix in ('.sql', '.py') and p.stem[:4].isdigit())
    return [p for p in files if p.stem not in applied]


def _apply(conn: sqlite3.Connection, path: Path) -> None:
    corpus = get_settings().corpus_db_path
    attached = path.suffix == '.py' and corpus.exists()
    if attached:  # SQLite forbids ATTACH inside a transaction
        conn.execute('ATTACH DATABASE ? AS corpus', (f'{corpus.resolve().as_uri()}?mode=ro',))
    try:
        conn.execute('BEGIN IMMEDIATE')
        try:
            if path.suffix == '.sql':
                # Statements run one at a time so the whole file stays inside this transaction.
                for statement in _statements(path.read_text(encoding='utf-8')):
                    conn.execute(statement)
            else:
                spec = importlib.util.spec_from_file_location(f'migration_{path.stem}', path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                module.upgrade(conn, attached)
            conn.execute('INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)',
                         (path.stem, now_iso()))
        except BaseException:
            conn.execute('ROLLBACK')
            raise
        conn.execute('COMMIT')
    finally:
        if attached:
            conn.execute('DETACH DATABASE corpus')


def _statements(script: str) -> list[str]:
    statements, buffer = [], ''
    for line in script.splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            if buffer.strip():
                statements.append(buffer.strip())
            buffer = ''
    if buffer.strip():
        raise ValueError('Migration ends with an incomplete SQL statement')
    return statements


def migrate() -> list[str]:
    """Apply all pending migrations; return the versions applied."""
    conn = connect()
    try:
        applied = []
        for path in pending(conn):
            log.info('Applying migration %s', path.name)
            _apply(conn, path)
            applied.append(path.stem)
        return applied
    finally:
        conn.close()


def current_version(conn: sqlite3.Connection) -> str | None:
    row = conn.execute('SELECT MAX(version) FROM schema_migrations').fetchone()
    return row[0] if row else None
