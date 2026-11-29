"""Run from repository root with the project venv; no relevance labels involved."""
from pathlib import Path
import hashlib
import json
import sqlite3
import numpy as np

data = Path('backend/data')
with sqlite3.connect(data / 'hadiths.db') as connection:
    rows = connection.execute('SELECT id, Arabic_Text FROM HADITHS ORDER BY id').fetchall()
ids = np.array([row[0] for row in rows])
with (data / 'hadiths.db').open('rb') as stream:
    database_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
reports = {}
for folder in sorted((data / 'embeddings').iterdir()):
    if not (folder / 'metadata.json').exists():
        continue
    metadata = json.loads((folder / 'metadata.json').read_text(encoding='utf-8'))
    matrix = np.load(folder / 'arabic_embeddings.npy', mmap_mode='r')
    assert np.array_equal(np.load(folder / 'hadith_ids.npy'), ids), folder.name
    assert list(matrix.shape) == metadata['shape'] and len(matrix) == len(ids), folder.name
    assert np.isfinite(matrix).all(), folder.name
    norms = np.linalg.norm(matrix, axis=1)
    assert np.allclose(norms, 1, atol=.002), folder.name
    samples = [0, len(ids)//2, len(ids)-1]
    for index in samples:
        scores = matrix @ matrix[index]
        assert scores[index] >= scores.max() - 1e-5, (folder.name, int(ids[index]))
    reports[folder.name] = {'shape': list(matrix.shape), 'ids_aligned': True, 'finite': True, 'maximum_norm_error': float(np.max(abs(norms-1))), 'stored_vector_self_retrieval_passed': len(samples), 'revision': metadata['resolved_revision'], 'database_bytes_match_embedding_snapshot': database_hash == metadata['corpus_sha256'], 'truncation_count_from_generation_report': metadata['truncated_documents']}
# Independently calculate a tiny fusion example, including a missing contribution.
rankings = [[10, 20], [20, 30]]
scores = {identifier: sum(1/(60+ranking.index(identifier)+1) for ranking in rankings if identifier in ranking) for identifier in (10,20,30)}
assert scores[20] == 1/62 + 1/61 and scores[10] == 1/61 and scores[30] == 1/62
assert len(reports) == 15
output = data / 'embeddings/integrity-report.json'
output.write_text(json.dumps({'database_sha256': database_hash, 'models': reports, 'rrf_arithmetic_check': 'passed', 'limitations': ['Stored-vector checks do not verify that the model encoded the intended text.', 'Generation truncation counts are reported, not independently recomputed here.', 'Database byte changes may reflect annotation tables rather than narration changes.']}, indent=2), encoding='utf-8')
print('All 15 models passed alignment, finite-value, norm and three self-retrieval checks; RRF arithmetic passed.')
print('Database snapshot byte match:', all(r['database_bytes_match_embedding_snapshot'] for r in reports.values()))
print(output)
