"""Admin API for validation rounds: status, guidelines, assignment, progress, agreement and export."""
import json
import sqlite3

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from core.db import get_db, now_iso, transaction
from core.deps import require_admin
from research import rounds
from research.assignment import Item, distribute

router = APIRouter(prefix='/admin/rounds', tags=['admin'], dependencies=[Depends(require_admin)])

# Allowed status changes. A closed round can be reopened; nothing goes back to draft.
TRANSITIONS = {'draft': {'open'}, 'open': {'closed'}, 'closed': {'open'}}


def _round(conn: sqlite3.Connection, round_id: int) -> sqlite3.Row:
    row = rounds.get_round(conn, round_id)
    if row is None:
        raise HTTPException(status_code=404, detail='Round not found')
    return row


@router.get('')
def list_rounds(conn: sqlite3.Connection = Depends(get_db)):
    rows = conn.execute('SELECT * FROM validation_rounds ORDER BY id DESC').fetchall()
    return {'rounds': [rounds.summary(conn, r) for r in rows]}


@router.get('/{round_id}')
def round_detail(round_id: int, conn: sqlite3.Connection = Depends(get_db)):
    row = _round(conn, round_id)
    strata = conn.execute('SELECT stratum_json, COUNT(*) AS n FROM round_items WHERE round_id = ?'
                          ' GROUP BY stratum_json ORDER BY n DESC', (round_id,)).fetchall()
    return {**rounds.summary(conn, row), 'guidelines_md': row['guidelines_md'],
            'strata': [{'stratum': json.loads(s['stratum_json']) if s['stratum_json'] else None, 'items': s['n']}
                       for s in strata]}


class RoundChange(BaseModel):
    status: str | None = Field(None, pattern='^(draft|open|closed)$')
    kind: str | None = Field(None, pattern='^(pilot|main)$')
    guidelines_md: str | None = Field(None, max_length=100_000)
    judgment_set: str | None = None


@router.patch('/{round_id}')
def change_round(round_id: int, body: RoundChange, conn: sqlite3.Connection = Depends(get_db)):
    row = _round(conn, round_id)
    with transaction(conn):
        if body.status is not None and body.status != row['status']:
            if body.status not in TRANSITIONS[row['status']]:
                raise HTTPException(status_code=400, detail=f'Cannot change a {row["status"]} round to {body.status}')
            if body.status == 'open':
                assigned = conn.execute('SELECT COUNT(*) FROM item_assignments a JOIN round_items i'
                                        ' ON i.id = a.round_item_id WHERE i.round_id = ?', (round_id,)).fetchone()[0]
                if not assigned:
                    raise HTTPException(status_code=400, detail='Assign the items before opening the round')
            conn.execute('UPDATE validation_rounds SET status = ? WHERE id = ?', (body.status, round_id))
        if body.kind is not None:
            conn.execute('UPDATE validation_rounds SET kind = ? WHERE id = ?', (body.kind, round_id))
        if body.guidelines_md is not None and body.guidelines_md != row['guidelines_md']:
            # A new version makes every annotator confirm the guidelines again.
            conn.execute('UPDATE validation_rounds SET guidelines_md = ?, guidelines_version = guidelines_version + 1'
                         ' WHERE id = ?', (body.guidelines_md, round_id))
        if body.judgment_set is not None:
            found = conn.execute('SELECT id FROM judgment_sets WHERE name = ?', (body.judgment_set,)).fetchone()
            if found is None:
                raise HTTPException(status_code=404, detail='Judgment set not found')
            conn.execute('UPDATE validation_rounds SET judgment_set_id = ? WHERE id = ?', (found['id'], round_id))
    return round_detail(round_id, conn)


class AssignRequest(BaseModel):
    annotators: list[str] = Field(min_length=1, max_length=200)
    overlap_k: int = Field(2, ge=2, le=20)
    seed: int = 0
    subset: str = Field('all', pattern='^(all|pilot|main)$')
    dry_run: bool = True


@router.post('/{round_id}/assign')
def assign(round_id: int, body: AssignRequest, conn: sqlite3.Connection = Depends(get_db)):
    """Deal the round's items to annotators (by username or pseudonym). Dry run by default."""
    row = _round(conn, round_id)
    if row['status'] == 'closed':
        raise HTTPException(status_code=400, detail='The round is closed')
    people = {}
    for r in conn.execute('SELECT id, username, pseudonym FROM annotators WHERE is_active = 1'):
        people[r['username']] = r['id']
        if r['pseudonym']:
            people[r['pseudonym']] = r['id']
    unknown = [a for a in body.annotators if a not in people]
    if unknown:
        raise HTTPException(status_code=400, detail=f'Unknown or inactive annotators: {", ".join(unknown)}')
    annotator_ids = list(dict.fromkeys(people[a] for a in body.annotators))
    where = {'all': '', 'pilot': ' AND is_pilot = 1', 'main': ' AND is_pilot = 0'}[body.subset]
    items = [Item(r['id'], r['query_id'], r['stratum_json'] or 'none', bool(r['is_overlap'])) for r in conn.execute(
        f'SELECT id, query_id, stratum_json, is_overlap FROM round_items WHERE round_id = ?{where}', (round_id,))]
    if not items:
        raise HTTPException(status_code=400, detail='No items to assign')
    already = conn.execute('SELECT COUNT(*) FROM item_assignments a JOIN round_items i ON i.id = a.round_item_id'
                           ' WHERE i.round_id = ?', (round_id,)).fetchone()[0]
    if already:
        raise HTTPException(status_code=409, detail=f'This round already has {already} assignments')
    try:
        assignments, matrix = distribute(items, annotator_ids, body.overlap_k, body.seed)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    names = {r['id']: r['pseudonym'] or r['username'] for r in conn.execute('SELECT id, username, pseudonym FROM annotators')}
    result = {'dry_run': body.dry_run, 'items': len(items), 'assignments': len(assignments),
              'per_annotator': {names[a]: {'items': sum(c.values()), 'by_stratum': c} for a, c in matrix.items()}}
    if not body.dry_run:
        with transaction(conn):
            conn.executemany('INSERT INTO item_assignments (round_item_id, annotator_id, position, assigned_at)'
                             ' VALUES (?, ?, ?, ?)', [(i, a, p, now_iso()) for i, a, p in assignments])
    return result


@router.delete('/{round_id}/assignments')
def clear_assignments(round_id: int, conn: sqlite3.Connection = Depends(get_db)):
    """Remove all assignments of a round that has no labels yet (to redo the distribution)."""
    _round(conn, round_id)
    with transaction(conn):
        labelled = conn.execute('SELECT COUNT(*) FROM labels l JOIN item_assignments a ON a.id = l.assignment_id'
                                ' JOIN round_items i ON i.id = a.round_item_id WHERE i.round_id = ?',
                                (round_id,)).fetchone()[0]
        if labelled:
            raise HTTPException(status_code=409, detail=f'{labelled} items are already labelled')
        removed = conn.execute('DELETE FROM item_assignments WHERE round_item_id IN'
                               ' (SELECT id FROM round_items WHERE round_id = ?)', (round_id,)).rowcount
    return {'removed': removed}


@router.get('/{round_id}/progress')
def round_progress(round_id: int, conn: sqlite3.Connection = Depends(get_db)):
    row = _round(conn, round_id)
    return {'round': rounds.summary(conn, row), 'annotators': rounds.progress(conn, round_id)}


@router.get('/{round_id}/agreement')
def round_agreement(round_id: int, conn: sqlite3.Connection = Depends(get_db)):
    return rounds.agreement_report(conn, _round(conn, round_id))


@router.get('/{round_id}/export')
def export(round_id: int, unblind: bool = False, conn: sqlite3.Connection = Depends(get_db)):
    row = _round(conn, round_id)
    body = '\n'.join(json.dumps(r, ensure_ascii=False) for r in rounds.export_rows(conn, row, unblind)) + '\n'
    suffix = '-unblinded' if unblind else ''
    return Response(body, media_type='application/x-ndjson',
                    headers={'Content-Disposition': f'attachment; filename="round-{round_id}{suffix}.jsonl"'})
