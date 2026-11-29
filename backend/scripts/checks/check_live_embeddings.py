"""Offline live/stored agreement check; unavailable cached checkpoints are explicit skips."""
import os
os.environ['HF_HUB_OFFLINE'] = '1'
import sys
from pathlib import Path
import json
import sqlite3
import gc
import numpy as np
sys.path.insert(0, str(Path('backend').resolve()))
from scripts.corpus.preprocess import normalize_arabic_text
from camel_tools.utils.dediac import dediac_ar
from sentence_transformers import SentenceTransformer

root = Path('backend/data/embeddings')
sample = [1, 18346, 14071]
with sqlite3.connect('backend/data/hadiths.db') as connection:
    texts = [normalize_arabic_text(dediac_ar(connection.execute('SELECT Arabic_Text FROM HADITHS WHERE id=?', (identifier,)).fetchone()[0])) for identifier in sample]
report = {}
for name in ('bge_m3', 'qwen3', 'e5', 'e5_instruct', 'gte_multilingual', 'badr', 'muffakir', 'fada', 'qulbert'):
    folder = root / name
    metadata = json.loads((folder / 'metadata.json').read_text())
    model = None
    try:
        model = SentenceTransformer(metadata['spec']['model'], revision=metadata['resolved_revision'], device='cpu', local_files_only=True, trust_remote_code=metadata['spec'].get('trust_remote_code', False), config_kwargs=metadata['spec'].get('model_options', {}))
        model.max_seq_length = metadata['effective_max_length']
        fresh = model.encode([metadata['spec']['prefix'] + text for text in texts], prompt='', normalize_embeddings=True)
        matrix = np.load(folder / 'arabic_embeddings.npy', mmap_mode='r')
        ids = np.load(folder / 'hadith_ids.npy')
        agreement = [float(fresh[j] @ matrix[np.flatnonzero(ids == identifier)[0]]) for j, identifier in enumerate(sample)]
        report[name] = {'status': 'passed' if min(agreement) > .999 else 'failed', 'cosines': agreement}
    except Exception as error:
        report[name] = {'status': 'not_verified', 'reason': str(error)}
    finally:
        del model
        gc.collect()
    print(name, report[name]['status'], flush=True)
(root / 'live-integrity-report.json').write_text(json.dumps({'sample_ids': sample, 'threshold': .999, 'models': report}, indent=2), encoding='utf-8')
