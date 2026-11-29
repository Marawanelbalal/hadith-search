"""Entry point shared by the admin upload endpoint and ``manage.py ingest``.

An ingestion runs in one write transaction. It is recorded in ``ingest_batches`` with the
file's SHA-256, so loading the same file under the same kind and name twice is a no-op.
Nothing is written when any row fails validation; a dry run validates, computes the same
change report and then rolls back.
"""
import hashlib
import json
import sqlite3

from core.db import now_iso
from research.ingest import loaders, parsing
from research.ingest.context import Context

KINDS = {
    'queries': loaders.load_queries,
    'rubrics': loaders.load_rubrics,
    'pool': loaders.load_pool,
    'judgments': loaders.load_judgments,
    'runs': loaders.load_runs,
    'validation_sample': loaders.load_validation_sample,
    'assignments': loaders.load_assignments,
}
MODES = ('merge', 'replace')


def ingest(conn: sqlite3.Connection, kind: str, data: bytes, *, name: str, mode: str = 'merge',
           dry_run: bool = False, actor_id: int | None = None, filename: str | None = None,
           options: dict | None = None) -> dict:
    if kind not in KINDS:
        raise ValueError(f'kind must be one of {sorted(KINDS)}')
    if mode not in MODES:
        raise ValueError(f'mode must be one of {MODES}')
    if not name or len(name) > 120:
        raise ValueError('name must be 1-120 characters')
    options = dict(options or {})
    identity = {'mode': mode, **_option_fingerprint(options)}
    digest = hashlib.sha256(data + json.dumps(identity, sort_keys=True).encode()).hexdigest()
    report = {'kind': kind, 'name': name, 'mode': mode, 'dry_run': dry_run, 'sha256': digest,
              'filename': filename, 'rows': 0, 'errors': [], 'warnings': [], 'changes': {}}

    previous = conn.execute('SELECT id, uploaded_at FROM ingest_batches WHERE kind = ? AND name = ? AND sha256 = ?',
                            (kind, name, digest)).fetchone()
    if previous:
        report.update(status='already_ingested', batch_id=previous['id'],
                      warnings=[f'this exact file was already ingested on {previous["uploaded_at"]}'])
        return report

    try:
        document = parsing.load(data)
    except parsing.ParseError as error:
        report.update(status='invalid', errors=[{'at': 'file', 'message': str(error)}])
        return report

    conn.execute('BEGIN IMMEDIATE')
    try:
        batch_id = conn.execute(
            'INSERT INTO ingest_batches (kind, name, filename, sha256, mode, uploaded_by, uploaded_at, row_count,'
            " report_json) VALUES (?, ?, ?, ?, ?, ?, ?, 0, '{}')",
            (kind, name, filename, digest, mode, actor_id, now_iso())).lastrowid
        ctx = Context(conn=conn, batch_id=batch_id, name=name, mode=mode, options=options)
        try:
            report['rows'] = KINDS[kind](ctx, document)
        except parsing.ParseError as error:
            ctx.error('file', str(error))
        except (KeyError, TypeError, AttributeError, ValueError) as error:
            # A whole-file shape (pooling file, rankings) that is close to a known one but malformed.
            ctx.error('file', f'unexpected file structure ({type(error).__name__}: {error})')
        report['errors'] = ctx.errors
        report['warnings'] = ctx.warnings
        report['changes'] = {table: dict(counts) for table, counts in ctx.changes.items()}
        if ctx.errors:
            report['status'] = 'invalid'
            conn.execute('ROLLBACK')
            return report
        report['status'] = 'dry_run' if dry_run else 'ingested'
        if dry_run:
            conn.execute('ROLLBACK')
            return report
        report['batch_id'] = batch_id
        conn.execute('UPDATE ingest_batches SET row_count = ?, report_json = ? WHERE id = ?',
                     (report['rows'], json.dumps(report, ensure_ascii=False), batch_id))
        conn.execute('COMMIT')
        return report
    except BaseException:
        conn.execute('ROLLBACK')
        raise


def _option_fingerprint(options: dict) -> dict:
    """Options that change what gets written are part of the file identity (companion files by hash)."""
    fingerprint = {}
    for key, value in sorted(options.items()):
        if isinstance(value, bytes):
            fingerprint[key] = hashlib.sha256(value).hexdigest()
        elif value is not None:
            fingerprint[key] = value
    return fingerprint
