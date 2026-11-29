import re
from pathlib import Path

from nltk.tokenize import word_tokenize
from nltk.corpus import wordnet, stopwords
from nltk import pos_tag
import pyarabic.araby as araby
from camel_tools.tokenizers.word import simple_word_tokenize
from camel_tools.utils.dediac import dediac_ar
from camel_tools.utils.normalize import normalize_alef_ar, normalize_alef_maksura_ar, normalize_teh_marbuta_ar
from scripts.retrieval.loading import get_mle, get_english_lemmatizer


def get_wordnet_pos(tag):
    return {'J': wordnet.ADJ, 'V': wordnet.VERB, 'R': wordnet.ADV}.get(tag[:1], wordnet.NOUN)


def lemmatize_english(tokens, lemmatizer):
    return [lemmatizer.lemmatize(word, get_wordnet_pos(tag)) for word, tag in pos_tag(tokens)]


def get_stop_words_english():
    return set(stopwords.words('english')) | {
        'say', 'narrate', 'told', 'informed', 'reported', 'transmitted', 'heard',
        'narration', 'authority', 'correct', 'weak', 'bin', 'ibn', 'abu', 'abi', 'hadith'}


def remove_stopwords_english(tokens):
    words = get_stop_words_english()
    return [word for word in tokens if word not in words and len(word) >= 3]


def preprocess_english(text, lemmatize=True):
    tokens = word_tokenize(re.sub(r'[^a-zA-Z\s]', '', text.lower()))
    if lemmatize:
        tokens = lemmatize_english(tokens, get_english_lemmatizer())
    return ' '.join(remove_stopwords_english(tokens))


def has_text(value):
    return value is not None and str(value).strip().lower() not in {'', 'nan', 'none', 'null'}


def normalize_token(token):
    token = normalize_alef_maksura_ar(normalize_alef_ar(dediac_ar(token)))
    return araby.normalize_hamza(token, method='tasheel')


def normalize_arabic_text(text):
    text = re.sub(r'[^\u0600-\u06FF\s]', ' ', text)
    text = normalize_alef_ar(text)
    text = normalize_alef_maksura_ar(text)
    text = normalize_teh_marbuta_ar(text)
    text = araby.normalize_hamza(text, method='tasheel')
    return re.sub(r'\s+', ' ', araby.strip_tatweel(text)).strip()


def preprocess_arabic(text, lemmatize=True):
    tokens = simple_word_tokenize(araby.strip_tatweel(text))
    tokens = [token for token in tokens if any('\u0621' <= c <= '\u064a' for c in token)]
    if lemmatize and tokens:
        analyses = get_mle().disambiguate(tokens)
        if len(analyses) != len(tokens):
            raise ValueError('Disambiguator token count mismatch')
        tokens = [word.analyses[0].analysis['lex'] if word.analyses else token
                  for token, word in zip(tokens, analyses)]
    tokens = [normalize_token(normalize_arabic_text(token)) for token in tokens]
    # ponytail: no POS/stopword filtering in either variant; preserves negation and isolates lemmatization.
    return ' '.join(tokens)


def run(database=None, lemmatize=True):
    import json
    import sqlite3
    import time
    from collections import Counter
    from contextlib import closing

    database = Path(database) if database else Path(__file__).resolve().parents[2] / 'data' / 'hadiths.db'
    if not database.is_file():
        raise FileNotFoundError(database)
    suffix = '' if lemmatize else '_Normalized'
    started = time.perf_counter()
    statistics = {}
    with closing(sqlite3.connect(database)) as connection:
        columns = {row[1] for row in connection.execute('PRAGMA table_info(HADITHS)')}
        prepared = {}
        for language, processor in (('Arabic', preprocess_arabic), ('English', preprocess_english)):
            for field in ('Text', 'Isnad', 'Matn'):
                source = f'{language}_{field}'
                if source not in columns:
                    if field == 'Text':
                        raise ValueError(f'Missing full-text column: {source}')
                    continue
                column = f'Preprocessed_{language}' + (f'_{field}' if field != 'Text' else '') + suffix
                vocabulary, token_count, empty, updates = Counter(), 0, 0, []
                for identifier, text in connection.execute(f'SELECT id, {source} FROM HADITHS ORDER BY id'):
                    processed = processor(text, lemmatize) if has_text(text) else ''
                    tokens = processed.split()
                    vocabulary.update(tokens)
                    token_count += len(tokens)
                    empty += int(not tokens)
                    updates.append((processed, identifier))
                prepared[column] = updates
                statistics[column] = {'documents': len(updates), 'tokens': token_count,
                                      'vocabulary': len(vocabulary), 'empty_documents': empty}
        with connection:
            for column, updates in prepared.items():
                if column not in columns:
                    connection.execute(f'ALTER TABLE HADITHS ADD COLUMN {column} TEXT')
                connection.executemany(f'UPDATE HADITHS SET {column} = ? WHERE id = ?', updates)
    report = {'columns': statistics, 'lemmatization': lemmatize,
              'lemmatizers': {'Arabic': 'calima-msa-r13', 'English': 'WordNet'} if lemmatize else {},
              'elapsed_seconds': time.perf_counter() - started}
    database.with_name(f'preprocessing{suffix.lower()}_report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))
    return report


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Preprocess bilingual narration, isnad, and matn into database columns')
    parser.add_argument('--database', type=Path)
    parser.add_argument('--no-lemmatization', action='store_true')
    args = parser.parse_args()
    run(args.database, not args.no_lemmatization)
