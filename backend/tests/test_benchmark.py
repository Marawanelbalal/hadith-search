"""Metrics on hand-computed examples, and the benchmark endpoints on a tiny synthetic benchmark."""
import json
import math

import pytest

from research import metrics


def test_ndcg_standard_discount_by_hand():
    qrels = {1: 2, 2: 1, 3: 0}
    # Gains 2^g - 1: hadith 2 (gain 1) at rank 1, hadith 1 (gain 3) at rank 2.
    dcg = 1 / math.log2(2) + 3 / math.log2(3)
    ideal = 3 / math.log2(2) + 1 / math.log2(3)
    assert metrics.ndcg_at_k([2, 1, 3], qrels, 10) == pytest.approx(dcg / ideal)
    assert metrics.ndcg_at_k([1, 2], qrels, 10) == pytest.approx(1.0)
    assert metrics.ndcg_at_k([9, 8], qrels, 10) == 0.0          # unjudged counts as non-relevant
    assert metrics.ndcg_at_k([1], {5: 0}, 10) == 0.0             # no relevant items: defined as 0


def test_recall_precision_judged_rr():
    qrels = {1: 2, 2: 1, 3: 0}
    assert metrics.recall_at_k([3, 1, 7], qrels, 2) == 0.5
    assert metrics.recall_at_k([3], {3: 0}, 5) is None
    assert metrics.precision_at_k([3, 1], qrels, 2) == 0.5
    assert metrics.judged_at_k([3, 7], qrels, 2) == 0.5
    assert metrics.reciprocal_rank([3, 7, 2], qrels) == pytest.approx(1 / 3)


def test_bootstrap_and_paired_comparison_are_deterministic():
    values = [0.1, 0.4, 0.5, 0.9, 0.3]
    ci = metrics.bootstrap_ci(values, 500, seed=1)
    assert ci == metrics.bootstrap_ci(values, 500, seed=1)
    assert ci[0] <= sum(values) / len(values) <= ci[1]
    result = metrics.paired_comparison([0.5, 0.6, 0.7], [0.4, 0.6, 0.2], 500, seed=1)
    assert result['wins'] == 2 and result['ties'] == 1 and result['losses'] == 0
    assert result['p_greater'] > 0.5
    assert metrics.kendall_tau(['a', 'b', 'c'], ['a', 'b', 'c']) == 1.0
    assert metrics.kendall_tau(['a', 'b', 'c'], ['c', 'b', 'a']) == -1.0


def jsonl(rows) -> bytes:
    return '\n'.join(json.dumps(r, ensure_ascii=False) for r in rows).encode('utf-8')


@pytest.fixture
def bench(client, accounts, app_env):
    import sqlite3
    corpus = sqlite3.connect(app_env / 'hadiths.db')
    corpus.executemany('INSERT INTO hadiths (id, Arabic_Text, Book) VALUES (?, ?, ?)', [(i, f'نص {i}', 'B') for i in range(2, 7)])
    corpus.commit()
    corpus.close()
    from core.db import connect
    from research.ingest import ingest
    conn = connect()
    ingest(conn, 'queries', jsonl([{'query_id': 'T1', 'query': 'س', 'tags': ['retrieval:dense']},
                                   {'query_id': 'T2', 'query': 'ص', 'tags': ['retrieval:sparse']}]), name='q')
    ingest(conn, 'judgments', jsonl([{'query_id': 'T1', 'hadith_id': 1, 'grade': 2},
                                     {'query_id': 'T1', 'hadith_id': 2, 'grade': 0},
                                     {'query_id': 'T2', 'hadith_id': 3, 'grade': 1},
                                     {'query_id': 'T2', 'hadith_id': 4, 'grade': 0}]), name='llm')
    # "good" ranks the relevant item first for both queries; "bad" ranks it second.
    ingest(conn, 'runs', json.dumps({'T1': {'good': {'1': 1, '2': 2}, 'bad': {'2': 1, '1': 2}},
                                     'T2': {'good': {'3': 1, '4': 2}, 'bad': {'4': 1, '3': 2}}}).encode(), name='r')
    conn.close()
    return accounts


def test_benchmark_table(client, bench):
    data = client.get('/admin/benchmark?depths=1,10&bootstrap=200', headers=bench['admin']).json()
    good, bad = data['systems']['r/good'], data['systems']['r/bad']
    assert good['mean']['ndcg@1'] == 1.0 and bad['mean']['ndcg@1'] == 0.0
    assert good['ci']['ndcg@10'] is not None
    assert [q['query_id'] for q in data['queries']] == ['T1', 'T2']
    dense = client.get('/admin/benchmark?depths=10&bootstrap=0&tag=retrieval:dense', headers=bench['admin']).json()
    assert [q['query_id'] for q in dense['queries']] == ['T1']
    assert client.get('/admin/benchmark', headers=bench['worker']).status_code == 403


def test_benchmark_compare(client, bench):
    result = client.get('/admin/benchmark/compare?a=r/good&b=r/bad&metric=ndcg@10&depths=10',
                        headers=bench['admin']).json()
    assert result['wins'] == 2 and result['mean_difference'] > 0
    assert client.get('/admin/benchmark/compare?a=r/good&b=nope', headers=bench['admin']).status_code == 404
