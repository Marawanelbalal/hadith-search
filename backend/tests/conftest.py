import importlib
import sqlite3
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))


def _make_corpus(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.execute('CREATE TABLE hadiths (id INTEGER PRIMARY KEY, Arabic_Text TEXT, English_Text TEXT, Book TEXT,'
                 ' Normalized_Grade TEXT, Hadith_Number TEXT, Chapter_Number TEXT,'
                 ' Chapter_Title_English TEXT, Chapter_Title_Arabic TEXT)')
    conn.execute("INSERT INTO hadiths VALUES (1, 'نص', 'text', 'Book A', 'Sahih', '1', '1', 'Ch', 'باب')")
    # A pre-migration annotator and kv pair stored in the corpus, as older versions did.
    conn.execute('CREATE TABLE annotators (id INTEGER PRIMARY KEY, username TEXT, password_hash TEXT,'
                 ' password_salt TEXT, created_at TEXT)')
    import hashlib
    legacy = hashlib.pbkdf2_hmac('sha256', b'legacy-password', b'salt', 100_000).hex()
    conn.execute("INSERT INTO annotators VALUES (7, 'legacy', ?, 'salt', '2025-01-01')", (legacy,))
    conn.execute('CREATE TABLE kv_pairs (id INTEGER PRIMARY KEY, topic TEXT, language TEXT, concept_en TEXT,'
                 ' concept_ar TEXT, entity_en TEXT, entity_ar TEXT, hadith_id INTEGER, hadith_en TEXT,'
                 ' hadith_ar TEXT, status TEXT, created_at TEXT, verified_at TEXT)')
    conn.execute("INSERT INTO kv_pairs VALUES (1, 't', 'BOTH', 'c', 'c', 'e', 'e', 1, '', '', 'pending', 'x', NULL)")
    conn.commit()
    conn.close()


@pytest.fixture
def app_env(tmp_path, monkeypatch):
    corpus = tmp_path / 'hadiths.db'
    _make_corpus(corpus)
    static = tmp_path / 'static'
    (static / 'assets').mkdir(parents=True)
    (static / 'index.html').write_text('<html>app shell</html>', encoding='utf-8')
    (tmp_path / 'secret.txt').write_text('outside the build', encoding='utf-8')
    monkeypatch.setenv('APP_MODE', 'annotation')
    monkeypatch.setenv('CORPUS_DB_PATH', str(corpus))
    monkeypatch.setenv('APP_DB_PATH', str(tmp_path / 'app.db'))
    monkeypatch.setenv('STATIC_DIR', str(static))
    monkeypatch.delenv('ALLOW_SIGNUP', raising=False)
    from core.settings import get_settings
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


@pytest.fixture
def client(app_env):
    import routers.auth
    importlib.reload(routers.auth)  # fresh rate limiters per test
    import main
    importlib.reload(main)
    with TestClient(main.app) as test_client:
        yield test_client


@pytest.fixture
def accounts(client):
    from core.accounts import create_account
    from core.db import connect
    conn = connect()
    create_account(conn, 'admin1', 'admin-password-1', 'admin')
    create_account(conn, 'worker1', 'worker-password-1', 'annotator')
    conn.close()

    def token(username, password):
        response = client.post('/auth/signin', json={'username': username, 'password': password})
        assert response.status_code == 200, response.text
        return {'Authorization': 'Bearer ' + response.json()['token']}

    return {'admin': token('admin1', 'admin-password-1'), 'worker': token('worker1', 'worker-password-1')}
