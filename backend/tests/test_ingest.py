"""Ingestion with tiny synthetic files (no real queries, rubrics or judgments)."""
import json

import pytest

RUBRIC = {'0': 'unrelated', '1': 'partly about the topic', '2': 'directly answers'}


def jsonl(rows) -> bytes:
    return '\n'.join(json.dumps(r, ensure_ascii=False) for r in rows).encode('utf-8')


@pytest.fixture
def db(client):
    from core.db import connect
    conn = connect()
    yield conn
    conn.close()


def run(db, kind, rows, name='t', **kw):
    from research.ingest import ingest
    data = rows if isinstance(rows, bytes) else jsonl(rows) if isinstance(rows, list) else json.dumps(rows).encode()
    return ingest(db, kind, data, name=name, **kw)


def count(db, table):
    return db.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]


def test_queries_with_tags_and_rubric(db):
    report = run(db, 'queries', [{'query_id': 'T1', 'query': 'نص', 'tags': ['retrieval:dense', 'topic:x'],
                                  'rubric': RUBRIC}])
    assert report['status'] == 'ingested', report
    assert report['changes']['queries']['inserted'] == 1
    assert count(db, 'query_tags') == 2 and count(db, 'rubrics') == 1
    # Tags for a facet are replaced; other facets stay.
    run(db, 'queries', [{'query_id': 'T1', 'tags': {'retrieval': 'sparse'}}], name='t2')
    tags = {(r[0], r[1]) for r in db.execute('SELECT facet, value FROM query_tags')}
    assert tags == {('retrieval', 'sparse'), ('topic', 'x')}


def test_dry_run_writes_nothing(db):
    report = run(db, 'queries', [{'query_id': 'T1', 'query': 'نص'}], dry_run=True)
    assert report['status'] == 'dry_run' and report['changes']['queries']['inserted'] == 1
    assert count(db, 'queries') == 0 and count(db, 'ingest_batches') == 0


def test_same_file_twice_is_a_noop(db):
    rows = [{'query_id': 'T1', 'query': 'نص'}]
    assert run(db, 'queries', rows)['status'] == 'ingested'
    assert run(db, 'queries', rows)['status'] == 'already_ingested'
    assert count(db, 'ingest_batches') == 1


def test_invalid_rows_block_the_whole_file(db):
    report = run(db, 'queries', [{'query_id': 'T1', 'query': 'ok'}, {'query_id': 'bad id!', 'query': 'x'},
                                 {'query_id': 'T2', 'query': 'y', 'rubric': {'0': 'a', '1': 'b'}}])
    assert report['status'] == 'invalid'
    assert {e['at'] for e in report['errors']} == {'line 2', 'line 3'}
    assert count(db, 'queries') == 0


@pytest.mark.parametrize('kind, document', [
    ('pool', {'queries': {'T1': {'hadith_ids': [1], 'runs': {'bm25': [{'score': 1.0}]}}}}),  # run item without id
    ('runs', {'queries': {'T1': {'runs': {'bm25': [{'score': 1.0}]}}}}),
    ('queries', {'queries': {'T1': 'just a string'}}),                                      # entry is not an object
])
def test_malformed_whole_file_shapes_are_reported_not_crashes(db, kind, document):
    report = run(db, kind, document)
    assert report['status'] == 'invalid' and report['errors'][0]['at'] == 'file', report
    assert count(db, 'ingest_batches') == 0


def test_rubric_versions(db):
    run(db, 'queries', [{'query_id': 'T1', 'query': 'نص', 'rubric': RUBRIC}])
    changed = {**RUBRIC, '2': 'directly and fully answers'}
    report = run(db, 'rubrics', {'T1': changed})
    assert report['status'] == 'ingested'
    assert any('rubric changed' in w for w in report['warnings'])
    versions = db.execute('SELECT version, is_current FROM rubrics ORDER BY version').fetchall()
    assert [tuple(v) for v in versions] == [(1, 0), (2, 1)]


def test_pool_from_rows_creates_query_and_snapshots_text(db):
    report = run(db, 'pool', [{'query_id': 'T1', 'hadith_id': 1, 'query': 'نص', 'rubric': RUBRIC}], name='p')
    assert report['status'] == 'ingested', report
    text = db.execute('SELECT text_snapshot FROM pool_items').fetchone()[0]
    assert text == 'نص'  # taken from the corpus when the row carries no text
    assert count(db, 'queries') == 1 and count(db, 'rubrics') == 1


def test_unknown_hadith_is_an_error(db):
    report = run(db, 'pool', [{'query_id': 'T1', 'hadith_id': 999, 'query': 'q'}], name='p')
    assert report['status'] == 'invalid'
    assert 'not in the corpus' in report['errors'][0]['message']


def test_judgments_flat_and_batched_with_replace(db):
    run(db, 'queries', [{'query_id': 'T1', 'query': 'نص'}])
    batched = [{'query_id': 'T1', 'model': 'm', 'status': 'valid',
                'judgments': [{'hadith_id': 1, 'grade': 2, 'justification': 'j'}]},
               {'query_id': 'T1', 'status': 'invalid_requires_review', 'judgments': []}]
    report = run(db, 'judgments', batched, name='set')
    assert report['status'] == 'ingested' and report['changes']['judgments']['inserted'] == 1
    assert any('skipped' in w for w in report['warnings'])
    bad = run(db, 'judgments', [{'query_id': 'T1', 'hadith_id': 1, 'grade': '2'}], name='set')
    assert bad['status'] == 'invalid'  # grades must be integers, not strings
    again = run(db, 'judgments', [{'query_id': 'T1', 'hadith_id': 1, 'grade': 0}], name='set', mode='replace')
    assert again['changes']['judgments'] == {'deleted': 1, 'inserted': 1}


def test_duplicate_pairs_rejected(db):
    run(db, 'queries', [{'query_id': 'T1', 'query': 'نص'}])
    report = run(db, 'judgments', [{'query_id': 'T1', 'hadith_id': 1, 'grade': 0},
                                   {'query_id': 'T1', 'hadith_id': 1, 'grade': 1}], name='set')
    assert report['status'] == 'invalid' and 'duplicate' in report['errors'][0]['message']


def test_runs_rankings_shape(db):
    report = run(db, 'runs', {'T1': {'sysA': {'1': 1}, 'sysB': {'1': 1}}}, name='depth')
    assert report['status'] == 'ingested'
    names = [r[0] for r in db.execute('SELECT name FROM runs ORDER BY name')]
    assert names == ['depth/sysA', 'depth/sysB']
    assert any('not an ingested query' in w for w in report['warnings'])


def test_validation_sample_with_companions_keeps_strata_admin_only(db):
    run(db, 'queries', [{'query_id': 'T1', 'query': 'نص', 'rubric': RUBRIC}])
    sample = [{'query_id': 'T1', 'hadith_id': 1, 'weight': 0.5, 'stratum': {'llm_grade': 2, 'tier': 'dense'}}]
    report = run(db, 'validation_sample', sample, name='round-1',
                 options={'overlap': jsonl([{'query_id': 'T1', 'hadith_id': 1}]), 'round_kind': 'pilot'})
    assert report['status'] == 'ingested', report
    item = db.execute('SELECT * FROM round_items').fetchone()
    assert item['is_overlap'] == 1 and item['book'] == 'Book A' and item['weight'] == 0.5
    assert json.loads(item['stratum_json'])['llm_grade'] == 2
    assert db.execute('SELECT kind FROM validation_rounds').fetchone()[0] == 'pilot'
    missing = run(db, 'validation_sample', sample, name='round-2',
                  options={'pilot': jsonl([{'query_id': 'T1', 'hadith_id': 9}])})
    assert missing['status'] == 'invalid' and 'not in the sample' in missing['errors'][0]['message']


def test_sample_items_missing_from_the_named_pool_are_flagged(db):
    run(db, 'pool', [{'query_id': 'T1', 'hadith_id': 1, 'query': 'نص', 'rubric': RUBRIC,
                      'text': 'judged text'}], name='p')
    run(db, 'queries', [{'query_id': 'T2', 'query': 'آخر', 'rubric': RUBRIC}])
    sample = [{'query_id': 'T1', 'hadith_id': 1}, {'query_id': 'T2', 'hadith_id': 1}]
    report = run(db, 'validation_sample', sample, name='round-p', options={'pool': 'p'})
    assert report['status'] == 'ingested', report
    assert any('not in pool' in w and 'T2/1' in w for w in report['warnings']), report['warnings']
    texts = dict(db.execute('SELECT query_id, text_snapshot FROM round_items'))
    assert texts == {'T1': 'judged text', 'T2': 'نص'}  # the pool's snapshot wins; corpus text is the fallback


def test_assignments(db, accounts):
    run(db, 'queries', [{'query_id': 'T1', 'query': 'نص', 'rubric': RUBRIC}])
    run(db, 'validation_sample', [{'query_id': 'T1', 'hadith_id': 1}], name='r')
    report = run(db, 'assignments', [{'annotator': 'worker1', 'query_id': 'T1', 'hadith_id': 1}], name='a',
                 options={'round': 'r'})
    assert report['status'] == 'ingested', report
    assert count(db, 'item_assignments') == 1
    unknown = run(db, 'assignments', [{'annotator': 'ghost', 'query_id': 'T1', 'hadith_id': 1}], name='a2',
                  options={'round': 'r'})
    assert unknown['status'] == 'invalid'


def test_admin_upload_endpoint(client, accounts):
    files = {'file': ('q.jsonl', jsonl([{'query_id': 'T1', 'query': 'نص'}]), 'application/json')}
    form = {'kind': 'queries', 'name': 'up'}
    assert client.post('/admin/ingest', data=form, files=files, headers=accounts['worker']).status_code == 403
    dry = client.post('/admin/ingest', data=form, files=files, headers=accounts['admin']).json()
    assert dry['status'] == 'dry_run'
    applied = client.post('/admin/ingest', data={**form, 'dry_run': 'false'}, files=files,
                          headers=accounts['admin']).json()
    assert applied['status'] == 'ingested'
    listed = client.get('/admin/queries', headers=accounts['admin']).json()['queries']
    assert [q['query_id'] for q in listed] == ['T1']
    assert client.get('/admin/ingest/batches', headers=accounts['admin']).json()['batches'][0]['name'] == 'up'


def test_admin_users(client, accounts):
    created = client.post('/admin/users', json={'username': 'newbie', 'password': 'long-password-1'},
                          headers=accounts['admin'])
    assert created.status_code == 201 and created.json()['pseudonym'].startswith('A')
    user_id = created.json()['id']
    changed = client.patch(f'/admin/users/{user_id}', json={'is_active': False}, headers=accounts['admin'])
    assert changed.json()['is_active'] == 0
    me = client.get('/auth/me', headers=accounts['admin']).json()['annotator']
    own = client.patch(f'/admin/users/{me["id"]}', json={'role': 'annotator'}, headers=accounts['admin'])
    assert own.status_code == 400
