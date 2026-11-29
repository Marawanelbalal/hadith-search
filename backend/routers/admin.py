"""Admin API: accounts, data ingestion and the research data catalogue."""
import json
import sqlite3

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from core.accounts import MIN_PASSWORD, ROLES, create_account, set_active, set_password
from core.db import get_db, transaction
from core.deps import require_admin
from core.settings import get_settings
from research.ingest import KINDS, ingest

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


# ---- accounts ---------------------------------------------------------------------------------

class NewUser(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r'^[A-Za-z0-9_.-]+$')
    password: str = Field(min_length=MIN_PASSWORD, max_length=256)
    role: str = Field('annotator', pattern='^(admin|annotator)$')


class UserChange(BaseModel):
    role: str | None = Field(None, pattern='^(admin|annotator)$')
    is_active: bool | None = None
    password: str | None = Field(None, min_length=MIN_PASSWORD, max_length=256)


def _user(conn: sqlite3.Connection, user_id: int) -> dict:
    row = conn.execute('SELECT id, username, role, pseudonym, is_active, created_at, last_login_at'
                       ' FROM annotators WHERE id = ?', (user_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail='User not found')
    return dict(row)


@router.get('/users')
def list_users(conn: sqlite3.Connection = Depends(get_db)):
    rows = conn.execute('SELECT id, username, role, pseudonym, is_active, created_at, last_login_at'
                        ' FROM annotators ORDER BY id').fetchall()
    return {'users': [dict(r) for r in rows], 'roles': list(ROLES)}


@router.post('/users', status_code=201)
def add_user(body: NewUser, conn: sqlite3.Connection = Depends(get_db)):
    try:
        user_id = create_account(conn, body.username, body.password, body.role)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return _user(conn, user_id)


@router.patch('/users/{user_id}')
def change_user(user_id: int, body: UserChange, admin: dict = Depends(require_admin),
                conn: sqlite3.Connection = Depends(get_db)):
    _user(conn, user_id)
    if user_id == admin['id'] and (body.role == 'annotator' or body.is_active is False):
        raise HTTPException(status_code=400, detail='You cannot demote or deactivate your own account')
    if body.role is not None:
        with transaction(conn):
            conn.execute('UPDATE annotators SET role = ? WHERE id = ?', (body.role, user_id))
    if body.is_active is not None:
        set_active(conn, user_id, body.is_active)
    if body.password is not None:
        set_password(conn, user_id, body.password)
    return _user(conn, user_id)


# ---- ingestion --------------------------------------------------------------------------------

async def _read(upload: UploadFile | None, limit: int) -> bytes | None:
    if upload is None:
        return None
    data = await upload.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(status_code=413, detail=f'{upload.filename} is larger than {limit // 2**20} MB')
    return data


@router.get('/ingest/kinds')
def ingest_kinds():
    return {'kinds': sorted(KINDS), 'modes': ['merge', 'replace']}


@router.post('/ingest')
async def upload(
    kind: str = Form(...),
    name: str = Form(..., min_length=1, max_length=120),
    mode: str = Form('merge'),
    dry_run: bool = Form(True),
    file: UploadFile = File(...),
    overlap: UploadFile | None = File(None),
    pilot: UploadFile | None = File(None),
    manifest: UploadFile | None = File(None),
    pool: str | None = Form(None),
    judgment_set: str | None = Form(None),
    round_kind: str | None = Form(None, pattern='^(pilot|main)$'),
    round: str | None = Form(None),
    admin: dict = Depends(require_admin),
    conn: sqlite3.Connection = Depends(get_db),
):
    """Validate and load one file. Dry run is the default: confirm by sending dry_run=false."""
    limit = get_settings().max_upload_mb * 2**20
    data = await _read(file, limit)
    options = {'overlap': await _read(overlap, limit), 'pilot': await _read(pilot, limit),
               'pool': pool, 'judgment_set': judgment_set, 'round_kind': round_kind, 'round': round}
    manifest_bytes = await _read(manifest, limit)
    if manifest_bytes:
        try:
            options['manifest'] = json.dumps(json.loads(manifest_bytes), ensure_ascii=False)
        except ValueError as error:
            raise HTTPException(status_code=400, detail='manifest is not valid JSON') from error
    try:
        # Parsing and loading a large file is slow, synchronous work: keep it off the event loop.
        return await run_in_threadpool(
            ingest, conn, kind, data, name=name, mode=mode, dry_run=dry_run, actor_id=admin['id'],
            filename=file.filename, options={k: v for k, v in options.items() if v is not None})
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.get('/ingest/batches')
def batches(limit: int = 100, conn: sqlite3.Connection = Depends(get_db)):
    rows = conn.execute('SELECT b.id, b.kind, b.name, b.filename, b.mode, b.uploaded_at, b.row_count,'
                        ' a.username AS uploaded_by FROM ingest_batches b LEFT JOIN annotators a'
                        ' ON a.id = b.uploaded_by ORDER BY b.id DESC LIMIT ?', (min(max(limit, 1), 500),)).fetchall()
    return {'batches': [dict(r) for r in rows]}


@router.get('/ingest/batches/{batch_id}')
def batch(batch_id: int, conn: sqlite3.Connection = Depends(get_db)):
    row = conn.execute('SELECT * FROM ingest_batches WHERE id = ?', (batch_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail='Batch not found')
    result = dict(row)
    result['report'] = json.loads(result.pop('report_json'))
    return result


# ---- catalogue --------------------------------------------------------------------------------

def _tags(conn: sqlite3.Connection) -> dict[str, dict[str, list[str]]]:
    tags: dict[str, dict[str, list[str]]] = {}
    for r in conn.execute('SELECT query_id, facet, value FROM query_tags ORDER BY facet, value'):
        tags.setdefault(r['query_id'], {}).setdefault(r['facet'], []).append(r['value'])
    return tags


@router.get('/queries')
def queries(conn: sqlite3.Connection = Depends(get_db)):
    tags = _tags(conn)
    rows = conn.execute(
        'SELECT q.query_id, q.text_ar, q.text_en, q.split, q.status, r.version AS rubric_version,'
        ' (SELECT COUNT(*) FROM judgments j WHERE j.query_id = q.query_id) AS judgments'
        ' FROM queries q LEFT JOIN rubrics r ON r.query_id = q.query_id AND r.is_current = 1'
        ' ORDER BY q.query_id').fetchall()
    return {'queries': [{**dict(r), 'tags': tags.get(r['query_id'], {})} for r in rows]}


@router.get('/queries/{query_id}')
def query_detail(query_id: str, conn: sqlite3.Connection = Depends(get_db)):
    row = conn.execute('SELECT * FROM queries WHERE query_id = ?', (query_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail='Query not found')
    rubrics = conn.execute('SELECT id, version, grade0, grade1, grade2, is_current, created_at FROM rubrics'
                           ' WHERE query_id = ? ORDER BY version', (query_id,)).fetchall()
    grades = conn.execute('SELECT s.name, j.grade, COUNT(*) AS n FROM judgments j JOIN judgment_sets s'
                          ' ON s.id = j.set_id WHERE j.query_id = ? GROUP BY s.name, j.grade', (query_id,)).fetchall()
    distribution: dict[str, dict[int, int]] = {}
    for g in grades:
        distribution.setdefault(g['name'], {})[g['grade']] = g['n']
    pools = conn.execute('SELECT p.name, COUNT(*) AS items FROM pool_items i JOIN pools p ON p.id = i.pool_id'
                         ' WHERE i.query_id = ? GROUP BY p.name', (query_id,)).fetchall()
    return {**dict(row), 'tags': _tags(conn).get(query_id, {}), 'rubrics': [dict(r) for r in rubrics],
            'judgments': distribution, 'pools': [dict(p) for p in pools]}


class CurrentRubric(BaseModel):
    version: int = Field(ge=1)


@router.patch('/queries/{query_id}/rubric/current')
def set_current_rubric(query_id: str, body: CurrentRubric, conn: sqlite3.Connection = Depends(get_db)):
    with transaction(conn):
        found = conn.execute('SELECT id FROM rubrics WHERE query_id = ? AND version = ?',
                             (query_id, body.version)).fetchone()
        if found is None:
            raise HTTPException(status_code=404, detail='Rubric version not found')
        conn.execute('UPDATE rubrics SET is_current = 0 WHERE query_id = ?', (query_id,))
        conn.execute('UPDATE rubrics SET is_current = 1 WHERE id = ?', (found['id'],))
    return query_detail(query_id, conn)


@router.get('/pools')
def pools(conn: sqlite3.Connection = Depends(get_db)):
    rows = conn.execute('SELECT p.id, p.name, p.created_at, COUNT(i.hadith_id) AS items,'
                        ' COUNT(DISTINCT i.query_id) AS queries FROM pools p LEFT JOIN pool_items i'
                        ' ON i.pool_id = p.id GROUP BY p.id ORDER BY p.id').fetchall()
    return {'pools': [dict(r) for r in rows]}


@router.get('/judgment-sets')
def judgment_sets(conn: sqlite3.Connection = Depends(get_db)):
    rows = conn.execute('SELECT s.id, s.name, s.kind, s.model, s.created_at, COUNT(j.hadith_id) AS judgments,'
                        ' COUNT(DISTINCT j.query_id) AS queries, SUM(j.grade >= 1) AS relevant'
                        ' FROM judgment_sets s LEFT JOIN judgments j ON j.set_id = s.id'
                        ' GROUP BY s.id ORDER BY s.id').fetchall()
    return {'judgment_sets': [dict(r) for r in rows]}


@router.get('/runs')
def runs(conn: sqlite3.Connection = Depends(get_db)):
    rows = conn.execute('SELECT r.id, r.name, r.system, r.created_at, COUNT(x.hadith_id) AS results,'
                        ' COUNT(DISTINCT x.query_id) AS queries, MAX(x.rank) AS depth FROM runs r'
                        ' LEFT JOIN run_results x ON x.run_id = r.id GROUP BY r.id ORDER BY r.name').fetchall()
    return {'runs': [dict(r) for r in rows]}


@router.get('/overview')
def overview(conn: sqlite3.Connection = Depends(get_db)):
    count = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
    return {
        'queries': count('SELECT COUNT(*) FROM queries'),
        'judgments': count('SELECT COUNT(*) FROM judgments'),
        'runs': count('SELECT COUNT(*) FROM runs'),
        'pools': count('SELECT COUNT(*) FROM pools'),
        'rounds': {r['status']: r['n'] for r in conn.execute(
            'SELECT status, COUNT(*) AS n FROM validation_rounds GROUP BY status')},
        'users': {r['role']: r['n'] for r in conn.execute('SELECT role, COUNT(*) AS n FROM annotators'
                                                          ' WHERE is_active = 1 GROUP BY role')},
        'recent_batches': batches(10, conn)['batches'],
    }
