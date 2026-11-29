"""Validation rounds: progress, agreement and export (admin side), shared by routes and the CLI."""
import json
import sqlite3
from collections import defaultdict

from research import agreement

LABEL_STATUSES = ('graded', 'unresolved', 'skipped')


def get_round(conn: sqlite3.Connection, round_id: int) -> sqlite3.Row | None:
    return conn.execute('SELECT * FROM validation_rounds WHERE id = ?', (round_id,)).fetchone()


def summary(conn: sqlite3.Connection, round_row: sqlite3.Row) -> dict:
    counts = conn.execute(
        'SELECT COUNT(*) AS items, SUM(is_overlap) AS overlap, SUM(is_pilot) AS pilot,'
        ' COUNT(DISTINCT query_id) AS queries FROM round_items WHERE round_id = ?', (round_row['id'],)).fetchone()
    work = conn.execute(
        'SELECT COUNT(a.id) AS assignments, COUNT(l.assignment_id) AS labelled,'
        ' COUNT(DISTINCT a.annotator_id) AS annotators FROM round_items i'
        ' JOIN item_assignments a ON a.round_item_id = i.id'
        ' LEFT JOIN labels l ON l.assignment_id = a.id WHERE i.round_id = ?', (round_row['id'],)).fetchone()
    judgment_set = None
    if round_row['judgment_set_id']:
        found = conn.execute('SELECT name FROM judgment_sets WHERE id = ?', (round_row['judgment_set_id'],)).fetchone()
        judgment_set = found['name'] if found else None
    pool = None
    if round_row['pool_id']:
        found = conn.execute('SELECT name FROM pools WHERE id = ?', (round_row['pool_id'],)).fetchone()
        pool = found['name'] if found else None
    return {
        'id': round_row['id'], 'name': round_row['name'], 'kind': round_row['kind'], 'status': round_row['status'],
        'guidelines_version': round_row['guidelines_version'], 'created_at': round_row['created_at'],
        'judgment_set': judgment_set, 'pool': pool,
        'items': counts['items'] or 0, 'overlap_items': counts['overlap'] or 0, 'pilot_items': counts['pilot'] or 0,
        'queries': counts['queries'] or 0, 'assignments': work['assignments'] or 0,
        'labelled': work['labelled'] or 0, 'annotators': work['annotators'] or 0,
    }


def progress(conn: sqlite3.Connection, round_id: int) -> list[dict]:
    rows = conn.execute(
        'SELECT u.id, u.username, u.pseudonym, COUNT(a.id) AS assigned,'
        " SUM(l.status = 'graded') AS graded, SUM(l.status = 'unresolved') AS unresolved,"
        " SUM(l.status = 'skipped') AS skipped, MAX(l.updated_at) AS last_activity,"
        ' SUM(l.active_ms) AS active_ms,'
        ' (SELECT MAX(o.guidelines_version) FROM onboarding_acks o WHERE o.annotator_id = u.id AND o.round_id = ?)'
        ' AS acked_version'
        ' FROM item_assignments a JOIN round_items i ON i.id = a.round_item_id'
        ' JOIN annotators u ON u.id = a.annotator_id LEFT JOIN labels l ON l.assignment_id = a.id'
        ' WHERE i.round_id = ? GROUP BY u.id ORDER BY u.pseudonym', (round_id, round_id)).fetchall()
    result = []
    for r in rows:
        done = (r['graded'] or 0) + (r['unresolved'] or 0) + (r['skipped'] or 0)
        result.append({**dict(r), 'graded': r['graded'] or 0, 'unresolved': r['unresolved'] or 0,
                       'skipped': r['skipped'] or 0, 'remaining': r['assigned'] - done,
                       'active_ms': r['active_ms'] or 0,
                       'median_ms_per_item': _median_ms(conn, round_id, r['id'])})
    return result


def _median_ms(conn: sqlite3.Connection, round_id: int, annotator_id: int) -> int | None:
    values = sorted(r[0] for r in conn.execute(
        'SELECT l.active_ms FROM labels l JOIN item_assignments a ON a.id = l.assignment_id'
        ' JOIN round_items i ON i.id = a.round_item_id WHERE i.round_id = ? AND a.annotator_id = ? AND l.active_ms > 0',
        (round_id, annotator_id)))
    return values[len(values) // 2] if values else None


def _labels(conn: sqlite3.Connection, round_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        'SELECT i.id AS item_id, i.query_id, i.hadith_id, i.weight, i.stratum_json, i.is_overlap, i.is_pilot,'
        ' u.pseudonym, l.status, l.grade FROM labels l JOIN item_assignments a ON a.id = l.assignment_id'
        ' JOIN round_items i ON i.id = a.round_item_id JOIN annotators u ON u.id = a.annotator_id'
        ' WHERE i.round_id = ?', (round_id,)).fetchall()


def agreement_report(conn: sqlite3.Connection, round_row: sqlite3.Row) -> dict:
    labels = _labels(conn, round_row['id'])
    status_counts = defaultdict(int)
    for row in labels:
        status_counts[row['status']] += 1
    graded = [r for r in labels if r['status'] == 'graded']

    by_item: dict[int, list[int]] = defaultdict(list)
    for row in graded:
        by_item[row['item_id']].append(row['grade'])
    report = {'labels': dict(status_counts),
              'note': 'Unresolved and skipped labels are excluded from every statistic and counted here.',
              'human_vs_human': agreement.between_raters(by_item.values())}

    if round_row['judgment_set_id']:
        llm = {(r['query_id'], r['hadith_id']): r['grade'] for r in conn.execute(
            'SELECT query_id, hadith_id, grade FROM judgments WHERE set_id = ?', (round_row['judgment_set_id'],))}
        matched = [r for r in graded if (r['query_id'], r['hadith_id']) in llm]
        pairs = [(llm[(r['query_id'], r['hadith_id'])], r['grade']) for r in matched]
        weights = [r['weight'] for r in matched]
        strata: dict[str, list] = defaultdict(list)
        for r, pair in zip(matched, pairs, strict=True):
            strata[_stratum_label(r['stratum_json'])].append(pair)
        report['llm_vs_human'] = {
            'labels_without_llm_grade': len(graded) - len(matched),
            'unweighted': agreement.summary(agreement.confusion(pairs)),
            'design_weighted': agreement.summary(agreement.confusion(pairs, weights)),
            'by_stratum': {name: {'n': len(p), 'raw_agreement': agreement.raw_agreement(agreement.confusion(p)),
                                  'binary_agreement': agreement.binary_agreement(agreement.confusion(p))}
                           for name, p in sorted(strata.items())},
            'per_annotator': _per_annotator(matched, pairs),
        }
    return report


def _per_annotator(rows, pairs) -> dict:
    grouped: dict[str, list] = defaultdict(list)
    for row, pair in zip(rows, pairs, strict=True):
        grouped[row['pseudonym']].append(pair)
    return {name: {'n': len(p), 'weighted_kappa': agreement.weighted_kappa(agreement.confusion(p)),
                   'raw_agreement': agreement.raw_agreement(agreement.confusion(p))}
            for name, p in sorted(grouped.items())}


def _stratum_label(stratum_json: str | None) -> str:
    if not stratum_json:
        return 'none'
    stratum = json.loads(stratum_json)
    return ', '.join(f'{k}={v}' for k, v in sorted(stratum.items()))


def export_rows(conn: sqlite3.Connection, round_row: sqlite3.Row, unblind: bool) -> list[dict]:
    llm = {}
    if unblind and round_row['judgment_set_id']:
        llm = {(r['query_id'], r['hadith_id']): r['grade'] for r in conn.execute(
            'SELECT query_id, hadith_id, grade FROM judgments WHERE set_id = ?', (round_row['judgment_set_id'],))}
    rows = conn.execute(
        'SELECT a.id AS assignment_id, u.pseudonym AS annotator, i.query_id, i.hadith_id, l.status, l.grade,'
        ' l.evidence_text, l.evidence_start, l.evidence_end, l.notes, l.active_ms, l.updated_at,'
        ' i.weight, i.stratum_json, i.frame_source, i.is_overlap, i.is_pilot'
        ' FROM item_assignments a JOIN round_items i ON i.id = a.round_item_id'
        ' JOIN annotators u ON u.id = a.annotator_id LEFT JOIN labels l ON l.assignment_id = a.id'
        ' WHERE i.round_id = ? ORDER BY u.pseudonym, a.position', (round_row['id'],)).fetchall()
    out = []
    for r in rows:
        record = {'round': round_row['name'], **{k: r[k] for k in (
            'annotator', 'assignment_id', 'query_id', 'hadith_id', 'status', 'grade', 'evidence_text',
            'evidence_start', 'evidence_end', 'notes', 'active_ms', 'updated_at')}}
        if unblind:
            record.update(weight=r['weight'], stratum=json.loads(r['stratum_json']) if r['stratum_json'] else None,
                          frame_source=r['frame_source'], is_overlap=bool(r['is_overlap']),
                          is_pilot=bool(r['is_pilot']), llm_grade=llm.get((r['query_id'], r['hadith_id'])))
        out.append(record)
    return out
