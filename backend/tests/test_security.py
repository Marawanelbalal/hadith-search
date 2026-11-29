import sqlite3
from datetime import datetime, timedelta, timezone


def test_static_traversal_serves_app_shell(client):
    for path in ('/..%2fsecret.txt', '/%2e%2e/secret.txt', '/../secret.txt', '/assets/..%2f..%2fsecret.txt'):
        response = client.get(path)
        assert 'outside the build' not in response.text, path


def test_unknown_api_path_is_json_404(client):
    response = client.get('/annotation/nope/deeper')
    assert response.status_code in (404, 401)
    assert response.headers['content-type'].startswith('application/json')


def test_security_headers(client):
    response = client.get('/healthz')
    assert response.status_code == 200
    assert response.headers['x-content-type-options'] == 'nosniff'
    assert response.headers['x-frame-options'] == 'DENY'
    assert "frame-ancestors 'none'" in response.headers['content-security-policy']


def test_signup_closed_by_default(client):
    response = client.post('/auth/signup', json={'username': 'someone', 'password': 'long-enough-pw'})
    assert response.status_code == 404


def test_missing_token_is_401_not_422(client):
    assert client.get('/auth/me').status_code == 401
    assert client.get('/kv-pairs').status_code == 401


def test_kv_mutations_need_admin(client, accounts):
    assert client.get('/kv-pairs', headers=accounts['worker']).status_code == 200
    body = {'status': 'verified'}
    assert client.post('/kv-pairs/1/verify', json=body).status_code == 401
    assert client.post('/kv-pairs/1/verify', json=body, headers=accounts['worker']).status_code == 403
    assert client.post('/kv-pairs/1/verify', json=body, headers=accounts['admin']).status_code == 200
    assert client.post('/kv-pairs/verify-batch', json=[], headers=accounts['worker']).status_code == 403


def test_agreement_and_hadith_lookup_need_admin_in_annotation_mode(client, accounts):
    assert client.get('/annotation/stats/agreement', headers=accounts['worker']).status_code == 403
    assert client.get('/hadith/1', headers=accounts['worker']).status_code == 403
    assert client.get('/hadith/1', headers=accounts['admin']).status_code == 200
    assert client.get('/hadith/999', headers=accounts['admin']).status_code == 404


def test_wrong_password_and_unknown_user_look_the_same(client, accounts):
    wrong = client.post('/auth/signin', json={'username': 'worker1', 'password': 'nope'})
    missing = client.post('/auth/signin', json={'username': 'ghost', 'password': 'nope'})
    assert wrong.status_code == missing.status_code == 401
    assert wrong.json() == missing.json()


def test_rate_limit(client):
    codes = [client.post('/auth/signin', json={'username': 'ghost', 'password': 'x'}).status_code
             for _ in range(11)]
    assert codes[:10] == [401] * 10
    assert codes[10] == 429


def test_legacy_account_migrated_and_rehashed(client, app_env):
    response = client.post('/auth/signin', json={'username': 'legacy', 'password': 'legacy-password'})
    assert response.status_code == 200
    assert response.json()['annotator']['pseudonym'] == 'A007'
    conn = sqlite3.connect(app_env / 'app.db')
    iterations = conn.execute("SELECT pw_iterations FROM annotators WHERE username = 'legacy'").fetchone()[0]
    kv = conn.execute('SELECT COUNT(*) FROM kv_pairs').fetchone()[0]
    conn.close()
    assert iterations == 600_000
    assert kv == 1


def test_sessions_store_digest_and_expire(client, accounts, app_env):
    token = accounts['worker']['Authorization'][7:]
    conn = sqlite3.connect(app_env / 'app.db')
    stored = [row[0] for row in conn.execute('SELECT token_sha256 FROM sessions')]
    assert token not in stored
    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    conn.execute('UPDATE sessions SET expires_at = ?', (past,))
    conn.commit()
    conn.close()
    assert client.get('/auth/me', headers=accounts['worker']).status_code == 401


def test_deactivated_account_cannot_sign_in(client, accounts):
    from core.accounts import set_active
    from core.db import connect
    conn = connect()
    account_id = conn.execute("SELECT id FROM annotators WHERE username = 'worker1'").fetchone()[0]
    set_active(conn, account_id, False)
    conn.close()
    assert client.get('/auth/me', headers=accounts['worker']).status_code == 401
    response = client.post('/auth/signin', json={'username': 'worker1', 'password': 'worker-password-1'})
    assert response.status_code == 401


def test_annotation_view_is_blinded(client, accounts):
    from routers.annotation import get_hadith_texts
    item = get_hadith_texts([1])[1]
    assert item['book'] == 'Book A' and item['arabic_hadith'] == 'نص'
    assert item['normalized_grade'] == item['reference'] == item['chapter_title_arabic'] == ''


def test_migrations_are_idempotent(client):
    from core.migrate import migrate
    assert migrate() == []
