"""Shared state for one ingestion: change counters, problems, corpus lookups and upserts."""
import hashlib
import json
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field

from pydantic import ValidationError

from core.db import connect_corpus, now_iso

MAX_ERRORS = 200


@dataclass
class Context:
    conn: sqlite3.Connection
    batch_id: int | None
    name: str
    mode: str
    options: dict
    errors: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    changes: dict = field(default_factory=lambda: defaultdict(lambda: defaultdict(int)))
    _corpus: dict[int, tuple[str, str]] | None = None

    # ---- problems -------------------------------------------------------------------------
    def error(self, location: str, message: str) -> None:
        if len(self.errors) < MAX_ERRORS:
            self.errors.append({'at': location, 'message': message})

    def validate(self, model, location: str, raw):
        """Return the parsed row, or None after recording why it is invalid."""
        if not isinstance(raw, dict):
            self.error(location, 'expected a JSON object')
            return None
        try:
            return model.model_validate(raw)
        except ValidationError as error:
            for problem in error.errors():
                where = '.'.join(str(p) for p in problem['loc']) or 'row'
                self.error(location, f'{where}: {problem["msg"]}')
            return None

    # ---- corpus ---------------------------------------------------------------------------
    def corpus(self, hadith_ids) -> dict[int, tuple[str, str]]:
        """Arabic text and book for the given ids (loaded once per ingestion, read-only)."""
        if self._corpus is None:
            self._corpus = {}
        missing = [h for h in set(hadith_ids) if h not in self._corpus]
        if missing:
            conn = connect_corpus()
            try:
                for start in range(0, len(missing), 900):
                    chunk = missing[start:start + 900]
                    marks = ','.join('?' * len(chunk))
                    for row in conn.execute(f'SELECT id, Arabic_Text, Book FROM hadiths WHERE id IN ({marks})', chunk):
                        self._corpus[row['id']] = (row['Arabic_Text'] or '', row['Book'] or '')
            finally:
                conn.close()
        return {h: self._corpus[h] for h in hadith_ids if h in self._corpus}

    def check_hadiths(self, rows: list[tuple[str, object]]) -> dict[int, tuple[str, str]]:
        known = self.corpus([row.hadith_id for _, row in rows])
        for location, row in rows:
            if row.hadith_id not in known:
                self.error(location, f'hadith_id {row.hadith_id} is not in the corpus')
        return known

    # ---- writes ---------------------------------------------------------------------------
    def upsert(self, table: str, keys: dict, values: dict) -> str:
        """Insert or update one row; count it as inserted, updated or unchanged."""
        where = ' AND '.join(f'{k} = ?' for k in keys)
        columns = list(values)
        existing = None
        if columns:
            existing = self.conn.execute(f'SELECT {", ".join(columns)} FROM {table} WHERE {where}',
                                         tuple(keys.values())).fetchone()
        else:
            existing = self.conn.execute(f'SELECT 1 FROM {table} WHERE {where}', tuple(keys.values())).fetchone()
        if existing is None:
            cols = list(keys) + columns
            self.conn.execute(f'INSERT INTO {table} ({", ".join(cols)}) VALUES ({", ".join("?" * len(cols))})',
                              tuple(keys.values()) + tuple(values.values()))
            outcome = 'inserted'
        elif columns and tuple(existing) != tuple(values.values()):
            sets = ', '.join(f'{c} = ?' for c in columns)
            self.conn.execute(f'UPDATE {table} SET {sets} WHERE {where}',
                              tuple(values.values()) + tuple(keys.values()))
            outcome = 'updated'
        else:
            outcome = 'unchanged'
        self.changes[table][outcome] += 1
        return outcome

    def deleted(self, table: str, count: int) -> None:
        if count:
            self.changes[table]['deleted'] += count

    # ---- shared entities -------------------------------------------------------------------
    def query_exists(self, query_id: str) -> bool:
        return self.conn.execute('SELECT 1 FROM queries WHERE query_id = ?', (query_id,)).fetchone() is not None

    def ensure_query(self, location: str, query_id: str, text: str | None) -> bool:
        """Make sure a query exists, creating it from text carried by the row when needed."""
        if self.query_exists(query_id):
            return True
        if not text:
            self.error(location, f'unknown query_id {query_id!r}; ingest queries first or include the query text')
            return False
        self.conn.execute('INSERT INTO queries (query_id, text_ar, batch_id, updated_at) VALUES (?, ?, ?, ?)',
                          (query_id, text, self.batch_id, now_iso()))
        self.changes['queries']['inserted'] += 1
        return True

    def ensure_rubric(self, query_id: str, texts: tuple[str, str, str]) -> int:
        """Return the id of this rubric version, adding a new current version when it changed."""
        digest = hashlib.sha256(json.dumps(texts, ensure_ascii=False).encode('utf-8')).hexdigest()
        current = self.conn.execute('SELECT id, sha256, version FROM rubrics WHERE query_id = ? AND is_current = 1',
                                    (query_id,)).fetchone()
        if current and current['sha256'] == digest:
            self.changes['rubrics']['unchanged'] += 1
            return current['id']
        same = self.conn.execute('SELECT id, version FROM rubrics WHERE query_id = ? AND sha256 = ?',
                                 (query_id, digest)).fetchone()
        self.conn.execute('UPDATE rubrics SET is_current = 0 WHERE query_id = ?', (query_id,))
        if same:
            self.conn.execute('UPDATE rubrics SET is_current = 1 WHERE id = ?', (same['id'],))
            self.warnings.append(f'{query_id}: rubric reverted to version {same["version"]}')
            self.changes['rubrics']['updated'] += 1
            return same['id']
        version = (self.conn.execute('SELECT MAX(version) FROM rubrics WHERE query_id = ?',
                                     (query_id,)).fetchone()[0] or 0) + 1
        cursor = self.conn.execute(
            'INSERT INTO rubrics (query_id, version, grade0, grade1, grade2, sha256, is_current, batch_id, created_at)'
            ' VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)', (query_id, version, *texts, digest, self.batch_id, now_iso()))
        if current:
            self.warnings.append(f'{query_id}: rubric changed (version {current["version"]} -> {version})')
        self.changes['rubrics']['inserted'] += 1
        return cursor.lastrowid

    def current_rubric_id(self, query_id: str) -> int | None:
        row = self.conn.execute('SELECT id FROM rubrics WHERE query_id = ? AND is_current = 1',
                                (query_id,)).fetchone()
        return row['id'] if row else None
