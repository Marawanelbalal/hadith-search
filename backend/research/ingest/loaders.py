"""One loader per kind. Each validates every record first and writes only if nothing failed."""
import json
from collections import Counter

from core.db import now_iso
from research.ingest import parsing
from research.ingest.context import Context
from research.ingest.schemas import (AssignmentRow, JudgmentRow, KeyRow, PoolRow, QueryRow, RubricRow, RunRow,
                                     SampleRow)


def _parse(ctx: Context, model, records) -> list:
    rows = []
    for location, raw in records:
        row = ctx.validate(model, location, raw)
        if row is not None:
            rows.append((location, row))
    return rows


def _no_duplicates(ctx: Context, rows, key) -> None:
    seen = {}
    for location, row in rows:
        k = key(row)
        if k in seen:
            ctx.error(location, f'duplicate of {seen[k]} ({", ".join(map(str, k))})')
        else:
            seen[k] = location


def load_queries(ctx: Context, document) -> int:
    rows = _parse(ctx, QueryRow, parsing.queries(document))
    _no_duplicates(ctx, rows, lambda r: (r.query_id,))
    for location, row in rows:
        if row.text_ar is None and not ctx.query_exists(row.query_id):
            ctx.error(location, f'new query {row.query_id!r} needs its text (text_ar or query)')
    if ctx.errors:
        return len(rows)
    for _, row in rows:
        if ctx.query_exists(row.query_id):
            fields = {k: v for k, v in (('text_ar', row.text_ar), ('text_en', row.text_en),
                                        ('split', row.split), ('status', row.status)) if v is not None}
            if fields:
                old = ctx.conn.execute(f'SELECT {", ".join(fields)} FROM queries WHERE query_id = ?',
                                       (row.query_id,)).fetchone()
                if tuple(old) != tuple(fields.values()):
                    sets = ', '.join(f'{k} = ?' for k in fields)
                    ctx.conn.execute(f'UPDATE queries SET {sets}, updated_at = ?, batch_id = ? WHERE query_id = ?',
                                     (*fields.values(), now_iso(), ctx.batch_id, row.query_id))
                    ctx.changes['queries']['updated'] += 1
                else:
                    ctx.changes['queries']['unchanged'] += 1
        else:
            ctx.conn.execute('INSERT INTO queries (query_id, text_ar, text_en, split, status, batch_id, updated_at)'
                             ' VALUES (?, ?, ?, ?, ?, ?, ?)',
                             (row.query_id, row.text_ar, row.text_en, row.split or 'test', row.status or 'active',
                              ctx.batch_id, now_iso()))
            ctx.changes['queries']['inserted'] += 1
        if row.tags is not None:
            # Tags in the file replace the query's tags for the facets it mentions.
            for facet, values in row.tags.items():
                removed = ctx.conn.execute('DELETE FROM query_tags WHERE query_id = ? AND facet = ? AND value NOT IN'
                                           f' ({",".join("?" * len(values))})',
                                           (row.query_id, facet, *values)).rowcount
                ctx.deleted('query_tags', removed)
                for value in values:
                    ctx.upsert('query_tags', {'query_id': row.query_id, 'facet': facet, 'value': value}, {})
        if row.rubric is not None:
            ctx.ensure_rubric(row.query_id, row.rubric)
    return len(rows)


def load_rubrics(ctx: Context, document) -> int:
    rows = _parse(ctx, RubricRow, parsing.rubrics(document))
    _no_duplicates(ctx, rows, lambda r: (r.query_id,))
    for location, row in rows:
        if not ctx.query_exists(row.query_id):
            ctx.error(location, f'unknown query_id {row.query_id!r}; ingest queries first')
    if not ctx.errors:
        for _, row in rows:
            ctx.ensure_rubric(row.query_id, row.rubric)
    return len(rows)


def load_pool(ctx: Context, document) -> int:
    rows = _parse(ctx, PoolRow, parsing.pool(document))
    _no_duplicates(ctx, rows, lambda r: (r.query_id, r.hadith_id))
    corpus = ctx.check_hadiths(rows)
    for location, row in rows:
        if not row.query and not ctx.query_exists(row.query_id):
            ctx.error(location, f'unknown query_id {row.query_id!r}; ingest queries first or include the query text')
    if ctx.errors:
        return len(rows)
    pool = ctx.conn.execute('SELECT id FROM pools WHERE name = ?', (ctx.name,)).fetchone()
    if pool is None:
        pool_id = ctx.conn.execute('INSERT INTO pools (name, manifest_json, batch_id, created_at) VALUES (?, ?, ?, ?)',
                                   (ctx.name, ctx.options.get('manifest'), ctx.batch_id, now_iso())).lastrowid
        ctx.changes['pools']['inserted'] += 1
    else:
        pool_id = pool['id']
        if ctx.options.get('manifest'):
            ctx.conn.execute('UPDATE pools SET manifest_json = ? WHERE id = ?', (ctx.options['manifest'], pool_id))
        if ctx.mode == 'replace':
            ctx.deleted('pool_items', ctx.conn.execute('DELETE FROM pool_items WHERE pool_id = ?', (pool_id,)).rowcount)
    rubrics_seen = set()
    for location, row in rows:
        ctx.ensure_query(location, row.query_id, row.query)
        if row.rubric is not None and row.query_id not in rubrics_seen:
            ctx.ensure_rubric(row.query_id, row.rubric)
            rubrics_seen.add(row.query_id)
        text = row.text or corpus[row.hadith_id][0]
        ctx.upsert('pool_items', {'pool_id': pool_id, 'query_id': row.query_id, 'hadith_id': row.hadith_id},
                   {'text_snapshot': text, 'sources_json': json.dumps(sorted(row.sources)) if row.sources else None})
    return len(rows)


def load_judgments(ctx: Context, document) -> int:
    records, warnings = parsing.judgments(document)
    ctx.warnings.extend(warnings)
    rows = _parse(ctx, JudgmentRow, records)
    _no_duplicates(ctx, rows, lambda r: (r.query_id, r.hadith_id))
    ctx.check_hadiths(rows)
    for query_id in {row.query_id for _, row in rows}:
        if not ctx.query_exists(query_id):
            ctx.error(query_id, f'unknown query_id {query_id!r}; ingest queries first')
    if ctx.errors:
        return len(rows)
    models = Counter(row.model for _, row in rows if row.model)
    model = models.most_common(1)[0][0] if models else None
    existing = ctx.conn.execute('SELECT id FROM judgment_sets WHERE name = ?', (ctx.name,)).fetchone()
    if existing is None:
        set_id = ctx.conn.execute('INSERT INTO judgment_sets (name, kind, model, batch_id, created_at)'
                                  ' VALUES (?, ?, ?, ?, ?)',
                                  (ctx.name, ctx.options.get('set_kind', 'llm'), model, ctx.batch_id,
                                   now_iso())).lastrowid
        ctx.changes['judgment_sets']['inserted'] += 1
    else:
        set_id = existing['id']
        if ctx.mode == 'replace':
            ctx.deleted('judgments', ctx.conn.execute('DELETE FROM judgments WHERE set_id = ?', (set_id,)).rowcount)
    if len(models) > 1:
        ctx.warnings.append(f'rows come from several models: {dict(models)}')
    for _, row in rows:
        ctx.upsert('judgments', {'set_id': set_id, 'query_id': row.query_id, 'hadith_id': row.hadith_id},
                   {'grade': row.grade, 'justification': row.justification,
                    'needs_second_opinion': int(row.needs_second_opinion), 'model': row.model})
    return len(rows)


def load_runs(ctx: Context, document) -> int:
    rows = _parse(ctx, RunRow, parsing.runs(document))
    _no_duplicates(ctx, rows, lambda r: (r.system, r.query_id, r.hadith_id))
    _no_duplicates(ctx, rows, lambda r: (r.system, r.query_id, f'rank {r.rank}'))
    ctx.check_hadiths(rows)
    if ctx.errors:
        return len(rows)
    for query_id in sorted({row.query_id for _, row in rows}):
        if not ctx.query_exists(query_id):
            ctx.warnings.append(f'run results for {query_id}, which is not an ingested query')
    run_ids = {}
    for system in sorted({row.system for _, row in rows}):
        name = f'{ctx.name}/{system}'
        existing = ctx.conn.execute('SELECT id FROM runs WHERE name = ?', (name,)).fetchone()
        if existing is None:
            run_ids[system] = ctx.conn.execute('INSERT INTO runs (name, system, config_json, batch_id, created_at)'
                                               ' VALUES (?, ?, ?, ?, ?)',
                                               (name, system, ctx.options.get('config'), ctx.batch_id,
                                                now_iso())).lastrowid
            ctx.changes['runs']['inserted'] += 1
        else:
            run_ids[system] = existing['id']
            if ctx.mode == 'replace':
                ctx.deleted('run_results', ctx.conn.execute('DELETE FROM run_results WHERE run_id = ?',
                                                            (existing['id'],)).rowcount)
    for _, row in rows:
        ctx.upsert('run_results', {'run_id': run_ids[row.system], 'query_id': row.query_id,
                                   'hadith_id': row.hadith_id}, {'rank': row.rank, 'score': row.score})
    return len(rows)


def _key_set(ctx: Context, label: str, data: bytes | None) -> set[tuple[str, int]]:
    if not data:
        return set()
    try:
        records = parsing._rows(parsing.load(data))
    except parsing.ParseError as error:
        ctx.error(label, str(error))
        return set()
    return {(row.query_id, row.hadith_id) for _, row in _parse(ctx, KeyRow, [(f'{label} {loc}', raw)
                                                                           for loc, raw in records])}


def load_validation_sample(ctx: Context, document) -> int:
    rows = _parse(ctx, SampleRow, parsing._rows(document))
    _no_duplicates(ctx, rows, lambda r: (r.query_id, r.hadith_id))
    corpus = ctx.check_hadiths(rows)
    keys = {(row.query_id, row.hadith_id) for _, row in rows}
    overlap = _key_set(ctx, 'overlap file', ctx.options.get('overlap'))
    pilot = _key_set(ctx, 'pilot file', ctx.options.get('pilot'))
    for label, subset in (('overlap file', overlap), ('pilot file', pilot)):
        for key in sorted(subset - keys):
            ctx.error(label, f'{key[0]}/{key[1]} is not in the sample')
    round_row = ctx.conn.execute('SELECT id, status FROM validation_rounds WHERE name = ?', (ctx.name,)).fetchone()
    if round_row and round_row['status'] != 'draft':
        ctx.error('round', f'round {ctx.name!r} is {round_row["status"]}; load a new sample as a new round')
    pool_id = judgment_set_id = None
    if ctx.options.get('pool'):
        found = ctx.conn.execute('SELECT id FROM pools WHERE name = ?', (ctx.options['pool'],)).fetchone()
        pool_id = found['id'] if found else ctx.error('options', f'unknown pool {ctx.options["pool"]!r}')
    if ctx.options.get('judgment_set'):
        found = ctx.conn.execute('SELECT id FROM judgment_sets WHERE name = ?',
                                 (ctx.options['judgment_set'],)).fetchone()
        judgment_set_id = found['id'] if found else ctx.error('options',
                                                              f'unknown judgment set {ctx.options["judgment_set"]!r}')
    for location, row in rows:
        task = row.task
        known = ctx.query_exists(row.query_id)
        if not (task and task.query) and not known:
            ctx.error(location, f'unknown query_id {row.query_id!r}; ingest queries first or include task.query')
        elif not (task and task.rubric) and (not known or ctx.current_rubric_id(row.query_id) is None):
            ctx.error(location, f'{row.query_id} has no rubric; ingest rubrics or include task.rubric')
    if ctx.errors:
        return len(rows)

    if round_row is None:
        round_id = ctx.conn.execute(
            'INSERT INTO validation_rounds (name, kind, pool_id, judgment_set_id, batch_id, created_at)'
            ' VALUES (?, ?, ?, ?, ?, ?)', (ctx.name, ctx.options.get('round_kind', 'main'), pool_id,
                                          judgment_set_id, ctx.batch_id, now_iso())).lastrowid
        ctx.changes['validation_rounds']['inserted'] += 1
    else:
        round_id = round_row['id']
        ctx.conn.execute('UPDATE validation_rounds SET pool_id = COALESCE(?, pool_id),'
                         ' judgment_set_id = COALESCE(?, judgment_set_id) WHERE id = ?',
                         (pool_id, judgment_set_id, round_id))
        if ctx.mode == 'replace':
            ctx.deleted('round_items', ctx.conn.execute('DELETE FROM round_items WHERE round_id = ?',
                                                        (round_id,)).rowcount)
    pool_text = {}
    if pool_id:
        pool_text = {(r['query_id'], r['hadith_id']): r['text_snapshot'] for r in ctx.conn.execute(
            'SELECT query_id, hadith_id, text_snapshot FROM pool_items WHERE pool_id = ?', (pool_id,))}
        # Annotators must see the text the LLM judged; items outside the pool fall back to corpus text.
        own_text = {(r.query_id, r.hadith_id) for _, r in rows if r.task and r.task.arabic_text}
        outside = sorted(keys - own_text - pool_text.keys())
        if outside:
            shown = ', '.join(f'{q}/{h}' for q, h in outside[:10]) + (' ...' if len(outside) > 10 else '')
            ctx.warnings.append(f'{len(outside)} sample item(s) not in pool {ctx.options["pool"]!r}; their text'
                                f' comes from the corpus: {shown}')
    for location, row in rows:
        task = row.task
        ctx.ensure_query(location, row.query_id, task.query if task else None)
        rubric_id = ctx.ensure_rubric(row.query_id, task.rubric) if task and task.rubric \
            else ctx.current_rubric_id(row.query_id)
        key = (row.query_id, row.hadith_id)
        text = (task.arabic_text if task and task.arabic_text else None) or pool_text.get(key) or corpus[row.hadith_id][0]
        ctx.upsert('round_items', {'round_id': round_id, 'query_id': row.query_id, 'hadith_id': row.hadith_id},
                   {'rubric_id': rubric_id, 'text_snapshot': text, 'book': corpus[row.hadith_id][1],
                    'weight': row.weight, 'stratum_json': json.dumps(row.stratum, ensure_ascii=False, sort_keys=True)
                    if row.stratum is not None else None, 'frame_source': row.frame_source,
                    'is_overlap': int(row.is_overlap or key in overlap), 'is_pilot': int(row.is_pilot or key in pilot)})
    return len(rows)


def load_assignments(ctx: Context, document) -> int:
    rows = _parse(ctx, AssignmentRow, parsing._rows(document))
    _no_duplicates(ctx, rows, lambda r: (r.annotator, r.query_id, r.hadith_id))
    round_name = ctx.options.get('round') or ctx.name
    round_row = ctx.conn.execute('SELECT id, status FROM validation_rounds WHERE name = ?', (round_name,)).fetchone()
    if round_row is None:
        ctx.error('round', f'unknown round {round_name!r}')
        return len(rows)
    if round_row['status'] == 'closed':
        ctx.error('round', f'round {round_name!r} is closed')
    items = {(r['query_id'], r['hadith_id']): r['id'] for r in ctx.conn.execute(
        'SELECT id, query_id, hadith_id FROM round_items WHERE round_id = ?', (round_row['id'],))}
    people = {}
    for r in ctx.conn.execute('SELECT id, username, pseudonym FROM annotators WHERE is_active = 1'):
        people[r['username']] = r['id']
        if r['pseudonym']:
            people[r['pseudonym']] = r['id']
    for location, row in rows:
        if row.annotator not in people:
            ctx.error(location, f'unknown or inactive annotator {row.annotator!r}')
        if (row.query_id, row.hadith_id) not in items:
            ctx.error(location, f'{row.query_id}/{row.hadith_id} is not an item of round {round_name!r}')
    if ctx.mode == 'replace':
        labelled = ctx.conn.execute('SELECT COUNT(*) FROM labels l JOIN item_assignments a ON a.id = l.assignment_id'
                                    ' JOIN round_items i ON i.id = a.round_item_id WHERE i.round_id = ?',
                                    (round_row['id'],)).fetchone()[0]
        if labelled:
            ctx.error('round', f'replace would drop {labelled} existing labels; use merge')
    if ctx.errors:
        return len(rows)
    if ctx.mode == 'replace':
        ctx.deleted('item_assignments', ctx.conn.execute(
            'DELETE FROM item_assignments WHERE round_item_id IN (SELECT id FROM round_items WHERE round_id = ?)',
            (round_row['id'],)).rowcount)
    next_position = Counter()
    for r in ctx.conn.execute('SELECT annotator_id, MAX(position) AS p FROM item_assignments a JOIN round_items i'
                              ' ON i.id = a.round_item_id WHERE i.round_id = ? GROUP BY annotator_id',
                              (round_row['id'],)):
        next_position[r['annotator_id']] = r['p'] + 1
    for _, row in rows:
        annotator_id = people[row.annotator]
        position = row.position if row.position is not None else next_position[annotator_id]
        next_position[annotator_id] = max(next_position[annotator_id], position + 1)
        item_id = items[(row.query_id, row.hadith_id)]
        existing = ctx.conn.execute('SELECT position FROM item_assignments WHERE round_item_id = ? AND annotator_id = ?',
                                    (item_id, annotator_id)).fetchone()
        if existing is None:
            ctx.conn.execute('INSERT INTO item_assignments (round_item_id, annotator_id, position, assigned_at)'
                             ' VALUES (?, ?, ?, ?)', (item_id, annotator_id, position, now_iso()))
            ctx.changes['item_assignments']['inserted'] += 1
        elif row.position is not None and existing['position'] != row.position:
            ctx.conn.execute('UPDATE item_assignments SET position = ? WHERE round_item_id = ? AND annotator_id = ?',
                             (row.position, item_id, annotator_id))
            ctx.changes['item_assignments']['updated'] += 1
        else:
            ctx.changes['item_assignments']['unchanged'] += 1
    return len(rows)
