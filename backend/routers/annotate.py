"""Annotator API. Blinded: items are addressed by an opaque assignment id and carry only the
query, its rubric, the narration text and the book name. Hadith ids, strata, weights, LLM grades
and other annotators' labels are never sent."""
import json
import sqlite3

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator

from core.db import get_db, now_iso, transaction
from core.deps import require_user

router = APIRouter(prefix='/annotate', tags=['annotate'])

MAX_ACTIVE_DELTA_MS = 30 * 60 * 1000  # one save never adds more than 30 minutes of active time


def _assignment(conn: sqlite3.Connection, assignment_id: int, user: dict) -> sqlite3.Row:
    row = conn.execute(
        'SELECT a.id, a.position, a.annotator_id, i.round_id, i.query_id, i.text_snapshot, i.book, i.rubric_id,'
        ' r.status AS round_status, r.guidelines_version FROM item_assignments a'
        ' JOIN round_items i ON i.id = a.round_item_id JOIN validation_rounds r ON r.id = i.round_id'
        ' WHERE a.id = ?', (assignment_id,)).fetchone()
    # Someone else's item looks exactly like a missing one.
    if row is None or row['annotator_id'] != user['id'] or row['round_status'] == 'draft':
        raise HTTPException(status_code=404, detail='Item not found')
    return row


def _round_for_user(conn: sqlite3.Connection, round_id: int, user: dict) -> sqlite3.Row:
    row = conn.execute(
        'SELECT r.* FROM validation_rounds r WHERE r.id = ? AND r.status != ? AND EXISTS'
        ' (SELECT 1 FROM item_assignments a JOIN round_items i ON i.id = a.round_item_id'
        '  WHERE i.round_id = r.id AND a.annotator_id = ?)', (round_id, 'draft', user['id'])).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail='Round not found')
    return row


def _acked(conn: sqlite3.Connection, user_id: int, round_id: int, version: int) -> bool:
    return conn.execute('SELECT 1 FROM onboarding_acks WHERE annotator_id = ? AND round_id = ? AND'
                        ' guidelines_version = ?', (user_id, round_id, version)).fetchone() is not None


def _label(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    return {k: row[k] for k in ('status', 'grade', 'evidence_text', 'evidence_start', 'evidence_end', 'notes',
                                'updated_at')}


@router.get('/rounds')
def my_rounds(user: dict = Depends(require_user), conn: sqlite3.Connection = Depends(get_db)):
    rows = conn.execute(
        'SELECT r.id, r.name, r.kind, r.status, r.guidelines_version, COUNT(a.id) AS assigned,'
        " SUM(l.status = 'graded') AS graded, SUM(l.status = 'unresolved') AS unresolved,"
        " SUM(l.status = 'skipped') AS skipped FROM validation_rounds r"
        ' JOIN round_items i ON i.round_id = r.id JOIN item_assignments a ON a.round_item_id = i.id'
        ' LEFT JOIN labels l ON l.assignment_id = a.id'
        " WHERE a.annotator_id = ? AND r.status != 'draft' GROUP BY r.id ORDER BY r.id DESC",
        (user['id'],)).fetchall()
    return {'rounds': [{
        'id': r['id'], 'name': r['name'], 'kind': r['kind'], 'status': r['status'], 'assigned': r['assigned'],
        'graded': r['graded'] or 0, 'unresolved': r['unresolved'] or 0, 'skipped': r['skipped'] or 0,
        'onboarded': _acked(conn, user['id'], r['id'], r['guidelines_version']),
    } for r in rows]}


@router.get('/rounds/{round_id}/onboarding')
def onboarding(round_id: int, user: dict = Depends(require_user), conn: sqlite3.Connection = Depends(get_db)):
    row = _round_for_user(conn, round_id, user)
    return {'round': {'id': row['id'], 'name': row['name'], 'kind': row['kind'], 'status': row['status']},
            'guidelines_md': row['guidelines_md'], 'guidelines_version': row['guidelines_version'],
            'acknowledged': _acked(conn, user['id'], round_id, row['guidelines_version'])}


@router.post('/rounds/{round_id}/onboarding/ack')
def acknowledge(round_id: int, user: dict = Depends(require_user), conn: sqlite3.Connection = Depends(get_db)):
    row = _round_for_user(conn, round_id, user)
    conn.execute('INSERT OR IGNORE INTO onboarding_acks (annotator_id, round_id, guidelines_version, at)'
                 ' VALUES (?, ?, ?, ?)', (user['id'], round_id, row['guidelines_version'], now_iso()))
    return {'acknowledged': True, 'guidelines_version': row['guidelines_version']}


@router.get('/rounds/{round_id}/items')
def my_items(round_id: int, status: str = 'all', offset: int = 0, limit: int = 100,
             user: dict = Depends(require_user), conn: sqlite3.Connection = Depends(get_db)):
    _round_for_user(conn, round_id, user)
    filters = {'all': '', 'todo': ' AND l.assignment_id IS NULL', 'unresolved': " AND l.status = 'unresolved'",
               'skipped': " AND l.status = 'skipped'", 'graded': " AND l.status = 'graded'"}
    if status not in filters:
        raise HTTPException(status_code=400, detail=f'status must be one of {sorted(filters)}')
    base = (' FROM item_assignments a JOIN round_items i ON i.id = a.round_item_id'
            ' LEFT JOIN labels l ON l.assignment_id = a.id WHERE i.round_id = ? AND a.annotator_id = ?'
            + filters[status])
    total = conn.execute('SELECT COUNT(*)' + base, (round_id, user['id'])).fetchone()[0]
    rows = conn.execute('SELECT a.id, a.position, i.query_id, l.status, l.grade' + base +
                        ' ORDER BY a.position LIMIT ? OFFSET ?',
                        (round_id, user['id'], min(max(limit, 1), 500), max(offset, 0))).fetchall()
    return {'total': total, 'items': [{'assignment_id': r['id'], 'position': r['position'], 'query_id': r['query_id'],
                                       'status': r['status'], 'grade': r['grade']} for r in rows]}


def _neighbours(conn: sqlite3.Connection, round_id: int, user_id: int, position: int) -> dict:
    def one(sql: str, params: tuple):
        row = conn.execute(sql, params).fetchone()
        return row[0] if row else None
    base = (' FROM item_assignments a JOIN round_items i ON i.id = a.round_item_id'
            ' LEFT JOIN labels l ON l.assignment_id = a.id WHERE i.round_id = ? AND a.annotator_id = ?')
    params = (round_id, user_id, position)
    return {
        'previous_id': one('SELECT a.id' + base + ' AND a.position < ? ORDER BY a.position DESC LIMIT 1', params),
        'next_id': one('SELECT a.id' + base + ' AND a.position > ? ORDER BY a.position LIMIT 1', params),
        # The next item still to do after this one, wrapping to the start of the queue.
        'next_todo_id': one('SELECT a.id' + base + ' AND l.assignment_id IS NULL AND a.position != ?'
                            ' ORDER BY a.position > ? DESC, a.position LIMIT 1', params + (position,)),
    }


@router.get('/items/{assignment_id}')
def item(assignment_id: int, user: dict = Depends(require_user), conn: sqlite3.Connection = Depends(get_db)):
    row = _assignment(conn, assignment_id, user)
    query = conn.execute('SELECT text_ar, text_en FROM queries WHERE query_id = ?', (row['query_id'],)).fetchone()
    rubric = conn.execute('SELECT grade0, grade1, grade2 FROM rubrics WHERE id = ?', (row['rubric_id'],)).fetchone()
    counts = conn.execute(
        'SELECT COUNT(*) AS total, COUNT(l.assignment_id) AS done FROM item_assignments a'
        ' JOIN round_items i ON i.id = a.round_item_id LEFT JOIN labels l ON l.assignment_id = a.id'
        ' WHERE i.round_id = ? AND a.annotator_id = ?', (row['round_id'], user['id'])).fetchone()
    label = conn.execute('SELECT * FROM labels WHERE assignment_id = ?', (assignment_id,)).fetchone()
    return {
        'assignment_id': row['id'], 'round_id': row['round_id'], 'round_status': row['round_status'],
        'position': row['position'], 'total': counts['total'], 'done': counts['done'],
        'query': {'text_ar': query['text_ar'], 'text_en': query['text_en']} if query else None,
        'rubric': {'0': rubric['grade0'], '1': rubric['grade1'], '2': rubric['grade2']} if rubric else None,
        'text': row['text_snapshot'], 'book': row['book'],
        'label': _label(label),
        'onboarded': _acked(conn, user['id'], row['round_id'], row['guidelines_version']),
        **_neighbours(conn, row['round_id'], user['id'], row['position']),
    }


class LabelIn(BaseModel):
    status: str = Field(pattern='^(graded|unresolved|skipped)$')
    grade: int | None = Field(None, ge=0, le=2)
    evidence_text: str | None = Field(None, max_length=5000)
    evidence_start: int | None = Field(None, ge=0)
    evidence_end: int | None = Field(None, ge=0)
    notes: str | None = Field(None, max_length=2000)
    active_ms_delta: int = Field(0, ge=0)

    @model_validator(mode='after')
    def consistent(self):
        if self.status == 'graded' and self.grade is None:
            raise ValueError('a graded item needs a grade')
        if self.status != 'graded':
            self.grade = None
        if self.grade in (1, 2) and not (self.evidence_text and self.evidence_text.strip()):
            raise ValueError('grades 1 and 2 need the supporting text from the narration')
        if (self.evidence_start is None) != (self.evidence_end is None):
            raise ValueError('evidence_start and evidence_end go together')
        return self


@router.put('/items/{assignment_id}/label')
def save_label(assignment_id: int, body: LabelIn, user: dict = Depends(require_user),
               conn: sqlite3.Connection = Depends(get_db)):
    row = _assignment(conn, assignment_id, user)
    if row['round_status'] != 'open':
        raise HTTPException(status_code=409, detail='This round is closed; labels can no longer change')
    if not _acked(conn, user['id'], row['round_id'], row['guidelines_version']):
        raise HTTPException(status_code=409, detail='Read and confirm the guidelines first')
    evidence = body.evidence_text.strip() if body.evidence_text and body.grade in (1, 2) else None
    start, end = (body.evidence_start, body.evidence_end) if evidence else (None, None)
    if evidence:
        text = row['text_snapshot']
        if start is not None and text[start:end] != body.evidence_text:
            raise HTTPException(status_code=400, detail='The selected evidence does not match the narration text')
        if start is None and evidence not in text:
            raise HTTPException(status_code=400, detail='The evidence must be copied from the narration text')
        if start is not None:
            evidence = body.evidence_text
    now = now_iso()
    delta = min(body.active_ms_delta, MAX_ACTIVE_DELTA_MS)
    notes = body.notes.strip() if body.notes and body.notes.strip() else None
    with transaction(conn):
        conn.execute(
            'INSERT INTO labels (assignment_id, status, grade, evidence_text, evidence_start, evidence_end, notes,'
            ' active_ms, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)'
            ' ON CONFLICT(assignment_id) DO UPDATE SET status = excluded.status, grade = excluded.grade,'
            ' evidence_text = excluded.evidence_text, evidence_start = excluded.evidence_start,'
            ' evidence_end = excluded.evidence_end, notes = excluded.notes,'
            ' active_ms = labels.active_ms + excluded.active_ms, updated_at = excluded.updated_at',
            (assignment_id, body.status, body.grade, evidence, start, end, notes, delta, now, now))
        conn.execute('INSERT INTO label_events (assignment_id, payload_json, at) VALUES (?, ?, ?)',
                     (assignment_id, json.dumps(body.model_dump(), ensure_ascii=False), now))
    label = conn.execute('SELECT * FROM labels WHERE assignment_id = ?', (assignment_id,)).fetchone()
    return {'label': _label(label), **_neighbours(conn, row['round_id'], user['id'], row['position'])}


@router.delete('/items/{assignment_id}/label')
def clear_label(assignment_id: int, user: dict = Depends(require_user), conn: sqlite3.Connection = Depends(get_db)):
    """Undo: the item goes back to 'to do'. The event log keeps the history."""
    row = _assignment(conn, assignment_id, user)
    if row['round_status'] != 'open':
        raise HTTPException(status_code=409, detail='This round is closed; labels can no longer change')
    with transaction(conn):
        conn.execute('DELETE FROM labels WHERE assignment_id = ?', (assignment_id,))
        conn.execute('INSERT INTO label_events (assignment_id, payload_json, at) VALUES (?, ?, ?)',
                     (assignment_id, json.dumps({'cleared': True}), now_iso()))
    return {'label': None, **_neighbours(conn, row['round_id'], user['id'], row['position'])}
