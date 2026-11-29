"""Run with python -m scripts.checks.check_full_text_corpus."""
from contextlib import closing
from pathlib import Path
import pickle
import sqlite3
import tempfile

from scripts.corpus.preprocess import preprocess_arabic, run as preprocess
from scripts.retrieval.build_inverted_index import run as index


def main():
    assert preprocess_arabic('لا تغضب', lemmatize=False) == 'لا تغضب'
    assert preprocess_arabic('إزالة') == 'ازاله'
    assert preprocess_arabic('إزالة', lemmatize=False) == 'ازاله'
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
        root = Path(directory)
        database = root / 'hadiths.db'
        with closing(sqlite3.connect(database)) as connection:
            connection.execute('CREATE TABLE HADITHS (id INTEGER PRIMARY KEY, Arabic_Text TEXT, English_Text TEXT)')
            connection.executemany('INSERT INTO HADITHS VALUES (?, ?, ?)', [(1, 'لا تغضب', 'Cats walk'), (2, '', '')])
            connection.commit()
        report = preprocess(database, lemmatize=False)
        assert report['columns']['Preprocessed_Arabic_Normalized']['documents'] == 2
        assert report['columns']['Preprocessed_English_Normalized']['empty_documents'] == 1
        index(database, root, lemmatize=False)
        with (root / 'arabic_inverted_index_normalized.pkl').open('rb') as stream:
            assert pickle.load(stream)['لا'] == [(1, 1)]
        with (root / 'document_lengths_normalized.pkl').open('rb') as stream:
            assert pickle.load(stream) == {1: (2, 2), 2: (0, 0)}
        with (root / 'english_inverted_index_normalized.pkl').open('rb') as stream:
            assert pickle.load(stream)['cats'] == [(1, 1)]
        preprocess(database, lemmatize=True)
        index(database, root, lemmatize=True)
        with (root / 'english_inverted_index.pkl').open('rb') as stream:
            assert pickle.load(stream)['cat'] == [(1, 1)]
        index(database, root, lemmatize=False)
        assert not list(root.glob('*.tmp'))
    print('Corpus/preprocessing/index checks passed')


if __name__ == '__main__':
    main()
