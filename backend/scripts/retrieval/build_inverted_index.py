import argparse
from collections import Counter
from contextlib import closing
import pickle
from pathlib import Path
import sqlite3


def create_term_frequency_dict(text):
    return dict(Counter(text.split()))


def run(database=None, output=None, lemmatize=True):
    database = Path(database) if database else Path(__file__).resolve().parents[2] / 'data' / 'hadiths.db'
    output = Path(output) if output else database.parent
    if not database.is_file():
        raise FileNotFoundError(database)
    column_suffix = '' if lemmatize else '_Normalized'
    arabic_index, english_index, lengths = {}, {}, {}
    with closing(sqlite3.connect(database.resolve().as_uri() + '?mode=ro', uri=True)) as connection:
        for identifier, arabic, english in connection.execute(
                f'SELECT id, Preprocessed_Arabic{column_suffix}, Preprocessed_English{column_suffix} FROM HADITHS ORDER BY id'):
            if arabic is None or english is None:
                raise ValueError(f'Document {identifier} has not been preprocessed')
            lengths[identifier] = (len(arabic.split()), len(english.split()))
            for text, index in ((arabic, arabic_index), (english, english_index)):
                for term, frequency in Counter(text.split()).items():
                    index.setdefault(term, []).append((identifier, frequency))
    if not lengths:
        raise ValueError('Refusing to build an empty corpus index')
    output.mkdir(parents=True, exist_ok=True)
    suffix = '' if lemmatize else '_normalized'
    artifacts = ((f'arabic_inverted_index{suffix}.pkl', arabic_index),
                 (f'english_inverted_index{suffix}.pkl', english_index),
                 (f'document_lengths{suffix}.pkl', lengths))
    for name, data in artifacts:
        destination = output / name
        temporary = destination.with_suffix('.pkl.tmp')
        with temporary.open('wb') as stream:
            pickle.dump(data, stream)
        temporary.replace(destination)
    print(f'Indexed {len(lengths)} documents; Arabic={len(arabic_index)} terms; English={len(english_index)} terms')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Build bilingual full-text inverted indexes')
    parser.add_argument('--database', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--no-lemmatization', action='store_true')
    args = parser.parse_args()
    run(args.database, args.output, not args.no_lemmatization)
