"""Copy annotation and KV data that older versions stored inside the corpus database.

The runner attaches the corpus read-only as schema ``corpus`` when the file exists.
Sessions are not copied: their tokens were stored in plain text, so everyone signs in again.
Copied accounts keep their 100k-iteration hashes and are re-hashed at their next sign-in.
"""
import sqlite3

LEGACY_ITERATIONS = 100_000


def upgrade(conn: sqlite3.Connection, corpus_attached: bool) -> None:
    if not corpus_attached:
        return
    tables = {row[0] for row in conn.execute("SELECT name FROM corpus.sqlite_master WHERE type = 'table'")}
    if 'annotators' in tables:
        conn.execute(
            'INSERT INTO annotators (id, username, password_hash, password_salt, pw_iterations, role,'
            ' is_active, pseudonym, created_at)'
            " SELECT id, username, password_hash, password_salt, ?, 'annotator', 1,"
            " printf('A%03d', id), created_at FROM corpus.annotators",
            (LEGACY_ITERATIONS,),
        )
    copies = {
        'assignments': 'id, annotator_id, query_id, assigned_at',
        'annotations': 'annotator_id, query_id, hadith_id, label, created_at, updated_at',
        'annotation_progress': 'annotator_id, query_id, current_index',
        'kv_pairs': ('id, topic, language, concept_en, concept_ar, entity_en, entity_ar, hadith_id,'
                     ' hadith_en, hadith_ar, status, created_at, verified_at'),
    }
    for table, columns in copies.items():
        if table in tables:
            conn.execute(f'INSERT INTO {table} ({columns}) SELECT {columns} FROM corpus.{table}')
