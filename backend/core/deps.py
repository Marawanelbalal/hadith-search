"""Authentication dependencies shared by all routers."""
import sqlite3
from datetime import datetime, timedelta, timezone

from fastapi import Depends, Header, HTTPException

from core.db import get_db
from core.security import token_digest
from core.settings import get_settings

# Refresh the sliding expiry at most this often, to avoid a write on every request.
_TOUCH_INTERVAL = timedelta(minutes=5)


def _bearer(authorization: str | None) -> str:
    if not authorization or not authorization.startswith('Bearer ') or len(authorization) <= 7:
        raise HTTPException(status_code=401, detail='Not signed in', headers={'WWW-Authenticate': 'Bearer'})
    return authorization[7:]


def current_user(authorization: str | None = Header(None), conn: sqlite3.Connection = Depends(get_db)) -> dict:
    digest = token_digest(_bearer(authorization))
    row = conn.execute(
        'SELECT a.id, a.username, a.role, a.pseudonym, a.is_active, s.expires_at, s.last_seen_at'
        ' FROM sessions s JOIN annotators a ON a.id = s.annotator_id WHERE s.token_sha256 = ?',
        (digest,),
    ).fetchone()
    now = datetime.now(timezone.utc)
    if not row or not row['is_active'] or datetime.fromisoformat(row['expires_at']) <= now:
        if row:
            conn.execute('DELETE FROM sessions WHERE token_sha256 = ?', (digest,))
        raise HTTPException(status_code=401, detail='Session expired', headers={'WWW-Authenticate': 'Bearer'})
    if now - datetime.fromisoformat(row['last_seen_at']) > _TOUCH_INTERVAL:
        expires = now + timedelta(hours=get_settings().session_ttl_hours)
        conn.execute('UPDATE sessions SET last_seen_at = ?, expires_at = ? WHERE token_sha256 = ?',
                     (now.isoformat(), expires.isoformat(), digest))
    return {'id': row['id'], 'username': row['username'], 'role': row['role'], 'pseudonym': row['pseudonym']}


def require_user(user: dict = Depends(current_user)) -> dict:
    return user


def require_admin(user: dict = Depends(current_user)) -> dict:
    if user['role'] != 'admin':
        raise HTTPException(status_code=403, detail='Admin access required')
    return user
