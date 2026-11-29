"""Admin benchmark views computed from ingested runs and judgments."""
import sqlite3
from collections import OrderedDict
from threading import Lock

from fastapi import APIRouter, Depends, HTTPException, Query

from core.db import get_db
from core.deps import require_admin
from research import benchmark, metrics

router = APIRouter(prefix='/admin/benchmark', tags=['admin'], dependencies=[Depends(require_admin)])

_cache: OrderedDict = OrderedDict()
_cache_lock = Lock()
_CACHE_SIZE = 32


def _depths(value: str) -> list[int]:
    try:
        depths = sorted({int(d) for d in value.split(',') if d.strip()})
    except ValueError as error:
        raise HTTPException(status_code=400, detail='depths must be comma-separated integers') from error
    if not depths or depths[0] < 1 or depths[-1] > 1000 or len(depths) > 6:
        raise HTTPException(status_code=400, detail='depths must be 1-6 integers between 1 and 1000')
    return depths


def _resolve(conn: sqlite3.Connection, judgment_set: str | None, runs: str | None) -> tuple[int, list[int]]:
    if judgment_set:
        found = conn.execute('SELECT id FROM judgment_sets WHERE name = ?', (judgment_set,)).fetchone()
    else:
        found = conn.execute('SELECT id FROM judgment_sets ORDER BY id DESC LIMIT 1').fetchone()
    if found is None:
        raise HTTPException(status_code=404, detail='No judgment set; ingest judgments first')
    if runs:
        names = [r.strip() for r in runs.split(',') if r.strip()]
        rows = conn.execute(f'SELECT id, name FROM runs WHERE name IN ({",".join("?" * len(names))})', names).fetchall()
        missing = set(names) - {r['name'] for r in rows}
        if missing:
            raise HTTPException(status_code=404, detail=f'Unknown runs: {", ".join(sorted(missing))}')
        run_ids = [r['id'] for r in sorted(rows, key=lambda r: names.index(r['name']))]
    else:
        run_ids = [r['id'] for r in conn.execute('SELECT id FROM runs ORDER BY name')]
    if not run_ids:
        raise HTTPException(status_code=404, detail='No system runs; ingest runs first')
    return found['id'], run_ids


def _cached_summary(conn: sqlite3.Connection, set_id: int, run_ids: list[int], depths: list[int], tag: str | None,
                    resamples: int, seed: int, round_id: int | None = None) -> dict:
    # Any new ingestion or label changes the key, so cached tables never go stale.
    version = conn.execute('SELECT COALESCE(MAX(id), 0) FROM ingest_batches').fetchone()[0]
    labels = conn.execute('SELECT COUNT(*), MAX(updated_at) FROM labels').fetchone() if round_id else (0, None)
    key = (set_id, tuple(run_ids), tuple(depths), tag, resamples, seed, round_id, version, tuple(labels))
    with _cache_lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    override = None
    if round_id is not None:
        override, _ = benchmark.human_qrels(conn, round_id, benchmark.load_qrels(conn, set_id))
    result = benchmark.summary(conn, set_id, run_ids, depths, tag, resamples, seed, override)
    with _cache_lock:
        _cache[key] = result
        while len(_cache) > _CACHE_SIZE:
            _cache.popitem(last=False)
    return result


@router.get('/options')
def options(conn: sqlite3.Connection = Depends(get_db)):
    return {
        'judgment_sets': [r['name'] for r in conn.execute('SELECT name FROM judgment_sets ORDER BY id DESC')],
        'runs': [r['name'] for r in conn.execute('SELECT name FROM runs ORDER BY name')],
        'tags': [f"{r['facet']}:{r['value']}" for r in conn.execute(
            'SELECT DISTINCT facet, value FROM query_tags ORDER BY facet, value')],
        'rounds': [{'id': r['id'], 'name': r['name']} for r in conn.execute(
            'SELECT id, name FROM validation_rounds ORDER BY id DESC')],
    }


@router.get('')
def table(judgment_set: str | None = None, runs: str | None = None, depths: str = '10,50,100',
          tag: str | None = None, bootstrap: int = Query(1000, ge=0, le=10000), seed: int = 0,
          conn: sqlite3.Connection = Depends(get_db)):
    """Mean nDCG/recall/precision per system with bootstrap CIs, plus the per-query matrix."""
    set_id, run_ids = _resolve(conn, judgment_set, runs)
    return _cached_summary(conn, set_id, run_ids, _depths(depths), tag, bootstrap, seed)


@router.get('/compare')
def compare(a: str, b: str, judgment_set: str | None = None, metric: str = 'ndcg@50', depths: str = '10,50,100',
            tag: str | None = None, bootstrap: int = Query(2000, ge=100, le=10000), seed: int = 0,
            conn: sqlite3.Connection = Depends(get_db)):
    """Paired per-query comparison of two runs on one metric."""
    set_id, run_ids = _resolve(conn, judgment_set, f'{a},{b}')
    data = _cached_summary(conn, set_id, run_ids, _depths(depths), tag, 0, seed)
    if metric not in next(iter(data['systems'].values()))['mean']:
        raise HTTPException(status_code=400, detail=f'Unknown metric {metric!r}')
    return {'a': a, 'b': b, 'metric': metric, **benchmark.compare(data['systems'], a, b, metric, bootstrap, seed)}


@router.get('/human-vs-llm')
def human_vs_llm(round_id: int, judgment_set: str | None = None, runs: str | None = None, metric: str = 'ndcg@50',
                 depths: str = '10,50,100', conn: sqlite3.Connection = Depends(get_db)):
    """How the system ordering changes when human grades replace LLM grades on the round's items."""
    set_id, run_ids = _resolve(conn, judgment_set, runs)
    parsed = _depths(depths)
    llm = _cached_summary(conn, set_id, run_ids, parsed, None, 0, 0)
    human = _cached_summary(conn, set_id, run_ids, parsed, None, 0, 0, round_id=round_id)
    _, replaced = benchmark.human_qrels(conn, round_id, {})
    if metric not in next(iter(llm['systems'].values()))['mean']:
        raise HTTPException(status_code=400, detail=f'Unknown metric {metric!r}')
    llm_order, human_order = benchmark.ordering(llm['systems'], metric), benchmark.ordering(human['systems'], metric)
    return {
        'metric': metric, 'items_with_human_grades': replaced,
        'kendall_tau': metrics.kendall_tau(llm_order, human_order),
        'systems': [{'system': s, 'llm': llm['systems'][s]['mean'][metric],
                     'human': human['systems'][s]['mean'][metric],
                     'llm_rank': llm_order.index(s) + 1, 'human_rank': human_order.index(s) + 1} for s in llm_order],
    }
