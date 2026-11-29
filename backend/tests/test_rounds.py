"""Validation rounds end to end with synthetic data: assign, onboard, label, agreement, export."""
import json
import sqlite3

import pytest

from research import agreement
from research.assignment import Item, distribute

RUBRIC = {'0': 'unrelated', '1': 'partly', '2': 'directly'}
# Fields that would break blinding if they ever reached an annotator.
FORBIDDEN = {'hadith_id', 'weight', 'stratum', 'stratum_json', 'llm_grade', 'is_overlap', 'is_pilot',
             'frame_source', 'grade_llm', 'judgment', 'reference', 'chapter', 'normalized_grade'}


def jsonl(rows) -> bytes:
    return '\n'.join(json.dumps(r, ensure_ascii=False) for r in rows).encode('utf-8')


@pytest.fixture
def round_setup(client, accounts, app_env):
    """Corpus has one hadith; add more so a round has several items."""
    corpus = sqlite3.connect(app_env / 'hadiths.db')
    corpus.executemany('INSERT INTO hadiths (id, Arabic_Text, Book) VALUES (?, ?, ?)',
                       [(i, f'نص رقم {i} فيه الصلاة', 'Book B') for i in range(2, 9)])
    corpus.commit()
    corpus.close()
    from core.accounts import create_account
    from core.db import connect
    from research.ingest import ingest
    conn = connect()
    create_account(conn, 'worker2', 'worker-password-2', 'annotator')
    ingest(conn, 'queries', jsonl([{'query_id': 'T1', 'query': 'سؤال', 'rubric': RUBRIC},
                                   {'query_id': 'T2', 'query': 'سؤال آخر', 'rubric': RUBRIC}]), name='q')
    ingest(conn, 'judgments', jsonl([{'query_id': 'T1', 'hadith_id': h, 'grade': h % 3} for h in range(1, 9)]),
           name='llm')
    sample = [{'query_id': 'T1' if h <= 4 else 'T2', 'hadith_id': h, 'weight': 1.5,
               'stratum': {'llm_grade': h % 3}} for h in range(1, 9)]
    report = ingest(conn, 'validation_sample', jsonl(sample), name='pilot', options={
        'overlap': jsonl([{'query_id': 'T1', 'hadith_id': 1}, {'query_id': 'T1', 'hadith_id': 2}]),
        'judgment_set': 'llm', 'round_kind': 'pilot'})
    assert report['status'] == 'ingested', report
    round_id = conn.execute('SELECT id FROM validation_rounds').fetchone()[0]
    conn.close()
    response = client.post('/auth/signin', json={'username': 'worker2', 'password': 'worker-password-2'})
    accounts['worker2'] = {'Authorization': 'Bearer ' + response.json()['token']}
    return round_id


def assign_and_open(client, accounts, round_id):
    body = {'annotators': ['worker1', 'worker2'], 'overlap_k': 2, 'seed': 7, 'dry_run': False}
    assigned = client.post(f'/admin/rounds/{round_id}/assign', json=body, headers=accounts['admin'])
    assert assigned.status_code == 200, assigned.text
    opened = client.patch(f'/admin/rounds/{round_id}', json={'status': 'open', 'guidelines_md': '# Read me'},
                          headers=accounts['admin'])
    assert opened.status_code == 200, opened.text
    return assigned.json()


def first_item(client, headers, round_id):
    items = client.get(f'/annotate/rounds/{round_id}/items', headers=headers).json()['items']
    return client.get(f'/annotate/items/{items[0]["assignment_id"]}', headers=headers).json()


def test_distribute_balances_and_respects_overlap():
    items = [Item(i, f'Q{i % 3}', f's{i % 2}', i < 4) for i in range(20)]
    assignments, matrix = distribute(items, [10, 11, 12], overlap_k=2, seed=1)
    per_item = {}
    for item_id, annotator, _ in assignments:
        per_item.setdefault(item_id, set()).add(annotator)
    assert all(len(per_item[i]) == 2 for i in range(4))
    assert all(len(per_item[i]) == 1 for i in range(4, 20))
    loads = [sum(c.values()) for c in matrix.values()]
    assert max(loads) - min(loads) <= 1
    again, _ = distribute(items, [10, 11, 12], overlap_k=2, seed=1)
    assert again == assignments
    assert distribute(items, [10, 11, 12], overlap_k=2, seed=2)[0] != assignments


def test_distribute_groups_queue_by_query():
    items = [Item(i, f'Q{i % 4}', 's', False) for i in range(40)]
    assignments, _ = distribute(items, [1], seed=3)
    queries = [items[item_id].query_id for item_id, _, _ in sorted(assignments, key=lambda a: a[2])]
    changes = sum(1 for a, b in zip(queries, queries[1:]) if a != b)
    assert changes == 3  # four queries, each worked in one stretch


def test_assign_dry_run_then_apply(client, accounts, round_setup):
    dry = client.post(f'/admin/rounds/{round_setup}/assign', json={'annotators': ['worker1', 'worker2']},
                      headers=accounts['admin']).json()
    assert dry['dry_run'] and dry['assignments'] == 10  # 8 items, 2 of them twice
    result = assign_and_open(client, accounts, round_setup)
    assert result['assignments'] == 10
    again = client.post(f'/admin/rounds/{round_setup}/assign', json={'annotators': ['worker1'], 'dry_run': False},
                        headers=accounts['admin'])
    assert again.status_code == 409


def test_draft_rounds_are_invisible_and_cannot_open_unassigned(client, accounts, round_setup):
    assert client.get('/annotate/rounds', headers=accounts['worker']).json()['rounds'] == []
    response = client.patch(f'/admin/rounds/{round_setup}', json={'status': 'open'}, headers=accounts['admin'])
    assert response.status_code == 400


def test_annotator_payload_is_blinded(client, accounts, round_setup):
    assign_and_open(client, accounts, round_setup)
    item = first_item(client, accounts['worker'], round_setup)

    def keys(value):
        if isinstance(value, dict):
            for k, v in value.items():
                yield k
                yield from keys(v)
        elif isinstance(value, list):
            for v in value:
                yield from keys(v)

    assert not (set(keys(item)) & FORBIDDEN)
    assert item['book'] in ('Book A', 'Book B') and item['rubric'] == RUBRIC
    listed = client.get(f'/annotate/rounds/{round_setup}/items', headers=accounts['worker']).json()
    assert not (set(keys(listed)) & FORBIDDEN)


def test_other_annotators_items_look_missing(client, accounts, round_setup):
    assign_and_open(client, accounts, round_setup)
    item = first_item(client, accounts['worker'], round_setup)
    assert client.get(f'/annotate/items/{item["assignment_id"]}', headers=accounts['worker2']).status_code in (200, 404)
    mine = {i['assignment_id'] for i in client.get(f'/annotate/rounds/{round_setup}/items',
                                                   headers=accounts['worker2']).json()['items']}
    if item['assignment_id'] not in mine:
        assert client.get(f'/annotate/items/{item["assignment_id"]}', headers=accounts['worker2']).status_code == 404
        put = client.put(f'/annotate/items/{item["assignment_id"]}/label', json={'status': 'skipped'},
                         headers=accounts['worker2'])
        assert put.status_code == 404


def test_labelling_rules(client, accounts, round_setup):
    assign_and_open(client, accounts, round_setup)
    item = first_item(client, accounts['worker'], round_setup)
    url = f'/annotate/items/{item["assignment_id"]}/label'
    headers = accounts['worker']
    # Guidelines must be confirmed first.
    assert client.put(url, json={'status': 'graded', 'grade': 0}, headers=headers).status_code == 409
    client.post(f'/annotate/rounds/{round_setup}/onboarding/ack', headers=headers)
    # Grades 1 and 2 need evidence taken from the text.
    assert client.put(url, json={'status': 'graded', 'grade': 2}, headers=headers).status_code == 422
    assert client.put(url, json={'status': 'graded', 'grade': 2, 'evidence_text': 'not in the text'},
                      headers=headers).status_code == 400
    snippet = item['text'][:3]
    ok = client.put(url, json={'status': 'graded', 'grade': 2, 'evidence_text': snippet, 'evidence_start': 0,
                               'evidence_end': 3, 'active_ms_delta': 1500}, headers=headers)
    assert ok.status_code == 200, ok.text
    assert ok.json()['label']['grade'] == 2
    # Unresolved is not grade 0, and carries no grade.
    unresolved = client.put(url, json={'status': 'unresolved', 'grade': 1, 'notes': 'unsure'}, headers=headers)
    assert unresolved.json()['label'] == {**unresolved.json()['label'], 'status': 'unresolved', 'grade': None}
    # Undo returns the item to the to-do list.
    assert client.delete(url, headers=headers).json()['label'] is None
    # A new guidelines version requires confirming again.
    client.patch(f'/admin/rounds/{round_setup}', json={'guidelines_md': '# Changed'}, headers=accounts['admin'])
    assert client.put(url, json={'status': 'skipped'}, headers=headers).status_code == 409
    # Closed rounds are read-only.
    client.post(f'/annotate/rounds/{round_setup}/onboarding/ack', headers=headers)
    client.patch(f'/admin/rounds/{round_setup}', json={'status': 'closed'}, headers=accounts['admin'])
    assert client.put(url, json={'status': 'skipped'}, headers=headers).status_code == 409


def _label_everything(client, accounts, round_id, grade_for):
    for who in ('worker', 'worker2'):
        headers = accounts[who]
        client.post(f'/annotate/rounds/{round_id}/onboarding/ack', headers=headers)
        for entry in client.get(f'/annotate/rounds/{round_id}/items', headers=headers).json()['items']:
            item = client.get(f'/annotate/items/{entry["assignment_id"]}', headers=headers).json()
            grade = grade_for(item['text'])
            body = {'status': 'graded', 'grade': grade}
            if grade:
                body['evidence_text'] = 'الصلاة' if 'الصلاة' in item['text'] else item['text']
            response = client.put(f'/annotate/items/{entry["assignment_id"]}/label', json=body, headers=headers)
            assert response.status_code == 200, response.text


def test_progress_agreement_and_export(client, accounts, round_setup):
    assign_and_open(client, accounts, round_setup)
    _label_everything(client, accounts, round_setup, lambda text: 2 if 'الصلاة' in text else 0)
    progress = client.get(f'/admin/rounds/{round_setup}/progress', headers=accounts['admin']).json()
    assert sum(a['graded'] for a in progress['annotators']) == 10
    assert all(a['remaining'] == 0 for a in progress['annotators'])
    report = client.get(f'/admin/rounds/{round_setup}/agreement', headers=accounts['admin']).json()
    assert report['human_vs_human']['items'] == 2
    assert report['human_vs_human']['raw_agreement'] == 1.0
    # LLM grades exist for T1 only: 4 items, two of them labelled twice (overlap) -> 6 labels.
    assert report['llm_vs_human']['unweighted']['n'] == 6
    assert report['llm_vs_human']['labels_without_llm_grade'] == 4
    blind = client.get(f'/admin/rounds/{round_setup}/export', headers=accounts['admin'])
    rows = [json.loads(line) for line in blind.text.splitlines()]
    assert len(rows) == 10 and 'llm_grade' not in rows[0] and rows[0]['annotator'].startswith('A')
    unblinded = client.get(f'/admin/rounds/{round_setup}/export?unblind=true', headers=accounts['admin'])
    first = json.loads(unblinded.text.splitlines()[0])
    assert {'weight', 'stratum', 'llm_grade', 'is_overlap'} <= set(first)


def test_agreement_statistics():
    perfect = agreement.confusion([(0, 0), (1, 1), (2, 2), (2, 2)])
    assert agreement.weighted_kappa(perfect) == pytest.approx(1.0)
    assert agreement.raw_agreement(perfect) == 1.0
    opposite = agreement.confusion([(0, 2), (2, 0), (0, 2), (2, 0)])
    assert agreement.weighted_kappa(opposite) < 0
    near = agreement.confusion([(0, 1), (1, 2), (2, 2), (0, 0)])
    assert agreement.binary_agreement(near) == 0.75
    # Design weights change the estimate toward heavily weighted items.
    weighted = agreement.confusion([(0, 0), (2, 0)], [9.0, 1.0])
    assert agreement.raw_agreement(weighted) == pytest.approx(0.9)
    assert agreement.krippendorff_alpha([[0, 0], [1, 1], [2, 2]]) == pytest.approx(1.0)
    assert agreement.krippendorff_alpha([[0, 0, 0], [2, 2], [1, 1]]) == pytest.approx(1.0)
    assert agreement.krippendorff_alpha([[0, 2], [2, 0], [1, 1]]) < 0.2
    assert agreement.krippendorff_alpha([[1]]) is None


def test_alpha_matches_krippendorffs_published_example():
    """Krippendorff (2011), 'Computing Krippendorff's alpha-reliability': 4 coders, 12 units, ordinal 0.815."""
    n = None
    coders = [[1, 2, 3, 3, 2, 1, 4, 1, 2, n, n, n], [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, n, 3],
              [n, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, n], [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, n]]
    units = [[v for v in unit if v is not None] for unit in zip(*coders)]
    assert agreement.krippendorff_alpha(units) == pytest.approx(0.815, abs=5e-4)
