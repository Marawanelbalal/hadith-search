"""Benchmark tables computed from the database: runs scored against a judgment set."""
import sqlite3
from collections import defaultdict
from statistics import fmean

from research import metrics


def load_qrels(conn: sqlite3.Connection, set_id: int) -> dict[str, dict[int, int]]:
    qrels: dict[str, dict[int, int]] = defaultdict(dict)
    for r in conn.execute('SELECT query_id, hadith_id, grade FROM judgments WHERE set_id = ?', (set_id,)):
        qrels[r['query_id']][r['hadith_id']] = r['grade']
    return dict(qrels)


def load_rankings(conn: sqlite3.Connection, run_ids: list[int]) -> dict[int, dict[str, list[int]]]:
    rankings: dict[int, dict[str, list[int]]] = {run_id: defaultdict(list) for run_id in run_ids}
    marks = ','.join('?' * len(run_ids))
    for r in conn.execute(f'SELECT run_id, query_id, hadith_id FROM run_results WHERE run_id IN ({marks})'
                          ' ORDER BY run_id, query_id, rank', run_ids):
        rankings[r['run_id']][r['query_id']].append(r['hadith_id'])
    return rankings


def queries_with_tag(conn: sqlite3.Connection, tag: str | None) -> set[str] | None:
    if not tag:
        return None
    facet, _, value = tag.partition(':')
    return {r[0] for r in conn.execute('SELECT query_id FROM query_tags WHERE facet = ? AND value = ?', (facet, value))}


def evaluate(qrels: dict[str, dict[int, int]], rankings: dict[str, dict[str, list[int]]], depths: list[int],
             queries: list[str], resamples: int, seed: int) -> dict:
    """Per-system means (with bootstrap CIs) and the per-query matrix, over the given queries."""
    systems = {}
    for name, runs in rankings.items():
        rows = {q: metrics.per_query(runs.get(q, []), qrels[q], depths) for q in queries}
        means = {}
        for key in next(iter(rows.values()), {}):
            values = [row[key] for row in rows.values() if row[key] is not None]
            means[key] = fmean(values) if values else None
        cis = {f'ndcg@{k}': metrics.bootstrap_ci([rows[q][f'ndcg@{k}'] for q in queries], resamples, seed)
               for k in depths} if resamples else {}
        systems[name] = {'mean': means, 'ci': cis, 'per_query': rows,
                         'missing_queries': [q for q in queries if not runs.get(q)]}
    return systems


def summary(conn: sqlite3.Connection, set_id: int, run_ids: list[int], depths: list[int], tag: str | None,
            resamples: int, seed: int, qrels_override: dict[str, dict[int, int]] | None = None) -> dict:
    qrels = qrels_override if qrels_override is not None else load_qrels(conn, set_id)
    names = {r['id']: r['name'] for r in conn.execute(
        f'SELECT id, name FROM runs WHERE id IN ({",".join("?" * len(run_ids))})', run_ids)}
    raw = load_rankings(conn, run_ids)
    rankings = {names[i]: raw[i] for i in run_ids}
    allowed = queries_with_tag(conn, tag)
    queries = sorted(q for q in qrels if (allowed is None or q in allowed)
                     and any(r.get(q) for r in rankings.values()))
    texts = {r['query_id']: r['text_ar'] for r in conn.execute('SELECT query_id, text_ar FROM queries')}
    tags: dict[str, list[str]] = defaultdict(list)
    for r in conn.execute('SELECT query_id, facet, value FROM query_tags'):
        tags[r['query_id']].append(f"{r['facet']}:{r['value']}")
    return {
        'queries': [{'query_id': q, 'text': texts.get(q), 'tags': tags.get(q, []), 'judged': len(qrels[q]),
                     'relevant': sum(1 for g in qrels[q].values() if g >= 1)} for q in queries],
        'depths': depths,
        'systems': evaluate(qrels, rankings, depths, queries, resamples, seed),
    }


def human_qrels(conn: sqlite3.Connection, round_id: int, base: dict[str, dict[int, int]]) -> tuple[dict, int]:
    """LLM qrels with every human-graded round item replaced by the annotators' median grade."""
    grades: dict[tuple[str, int], list[int]] = defaultdict(list)
    for r in conn.execute(
            "SELECT i.query_id, i.hadith_id, l.grade FROM labels l JOIN item_assignments a ON a.id = l.assignment_id"
            " JOIN round_items i ON i.id = a.round_item_id WHERE i.round_id = ? AND l.status = 'graded'",
            (round_id,)):
        grades[(r['query_id'], r['hadith_id'])].append(r['grade'])
    merged = {q: dict(items) for q, items in base.items()}
    for (q, h), values in grades.items():
        merged.setdefault(q, {})[h] = sorted(values)[len(values) // 2]
    return merged, len(grades)


def ordering(systems: dict, key: str) -> list[str]:
    return sorted(systems, key=lambda s: -(systems[s]['mean'].get(key) or 0))


def compare(systems: dict, a: str, b: str, key: str, resamples: int, seed: int) -> dict:
    rows_a, rows_b = systems[a]['per_query'], systems[b]['per_query']
    queries = sorted(set(rows_a) & set(rows_b))
    result = metrics.paired_comparison([rows_a[q][key] for q in queries], [rows_b[q][key] for q in queries],
                                       resamples, seed)
    result['per_query'] = [{'query_id': q, 'a': rows_a[q][key], 'b': rows_b[q][key],
                            'difference': rows_a[q][key] - rows_b[q][key]} for q in queries]
    return result
