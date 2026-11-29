"""Account management shared by the sign-in routes and the admin CLI."""
import sqlite3
from datetime import datetime, timedelta, timezone

from core.db import now_iso, transaction
from core.security import PBKDF2_ITERATIONS, hash_password, new_token, token_digest
from core.settings import get_settings

MIN_PASSWORD = 10
ROLES = ('admin', 'annotator')


def create_account(conn: sqlite3.Connection, username: str, password: str, role: str = 'annotator') -> int:
    if role not in ROLES:
        raise ValueError(f'role must be one of {ROLES}')
    if not 3 <= len(username) <= 64:
        raise ValueError('username must be 3-64 characters')
    if not MIN_PASSWORD <= len(password) <= 256:
        raise ValueError(f'password must be {MIN_PASSWORD}-256 characters')
    digest, salt = hash_password(password)
    with transaction(conn):
        if conn.execute('SELECT 1 FROM annotators WHERE username = ?', (username,)).fetchone():
            raise ValueError('username already exists')
        cursor = conn.execute(
            'INSERT INTO annotators (username, password_hash, password_salt, pw_iterations, role, created_at)'
            ' VALUES (?, ?, ?, ?, ?, ?)',
            (username, digest, salt, PBKDF2_ITERATIONS, role, now_iso()),
        )
        account_id = cursor.lastrowid
        conn.execute('UPDATE annotators SET pseudonym = ? WHERE id = ?', (f'A{account_id:03d}', account_id))
    return account_id


def set_password(conn: sqlite3.Connection, account_id: int, password: str) -> None:
    if not MIN_PASSWORD <= len(password) <= 256:
        raise ValueError(f'password must be {MIN_PASSWORD}-256 characters')
    digest, salt = hash_password(password)
    with transaction(conn):
        conn.execute('UPDATE annotators SET password_hash = ?, password_salt = ?, pw_iterations = ? WHERE id = ?',
                     (digest, salt, PBKDF2_ITERATIONS, account_id))
        conn.execute('DELETE FROM sessions WHERE annotator_id = ?', (account_id,))


def set_active(conn: sqlite3.Connection, account_id: int, active: bool) -> None:
    with transaction(conn):
        conn.execute('UPDATE annotators SET is_active = ? WHERE id = ?', (int(active), account_id))
        if not active:
            conn.execute('DELETE FROM sessions WHERE annotator_id = ?', (account_id,))


def open_session(conn: sqlite3.Connection, account_id: int) -> str:
    token = new_token()
    now = datetime.now(timezone.utc)
    expires = now + timedelta(hours=get_settings().session_ttl_hours)
    with transaction(conn):
        conn.execute('DELETE FROM sessions WHERE annotator_id = ? AND expires_at <= ?', (account_id, now.isoformat()))
        conn.execute(
            'INSERT INTO sessions (token_sha256, annotator_id, created_at, last_seen_at, expires_at)'
            ' VALUES (?, ?, ?, ?, ?)',
            (token_digest(token), account_id, now.isoformat(), now.isoformat(), expires.isoformat()),
        )
        conn.execute('UPDATE annotators SET last_login_at = ? WHERE id = ?', (now.isoformat(), account_id))
    return token
