import logging
import sqlite3

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field

from core.accounts import MIN_PASSWORD, create_account, open_session
from core.db import get_db, transaction
from core.deps import require_user
from core.security import (PBKDF2_ITERATIONS, RateLimiter, burn_dummy_hash, hash_password, token_digest,
                           verify_password)
from core.settings import get_settings
from routers.annotation import assigned_queries

router = APIRouter(prefix="/auth", tags=["auth"])
log = logging.getLogger(__name__)

# Failed or not, every sign-in attempt counts: per account+client and per client.
_per_account = RateLimiter(limit=10, window_seconds=300)
_per_client = RateLimiter(limit=50, window_seconds=300)


class SigninRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class SignupRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r'^[A-Za-z0-9_.-]+$')
    password: str = Field(min_length=MIN_PASSWORD, max_length=256)


def _account(row: sqlite3.Row) -> dict:
    return {"id": row["id"], "username": row["username"], "role": row["role"], "pseudonym": row["pseudonym"]}


def _session_response(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    return {
        "token": open_session(conn, row["id"]),
        "annotator": _account(row),
        "assignments": assigned_queries(conn, row["id"]),
    }


@router.post("/signup")
def signup(req: SignupRequest, conn: sqlite3.Connection = Depends(get_db)):
    # Accounts are created by an admin (manage.py create-user); open signup is opt-in.
    if not get_settings().allow_signup:
        raise HTTPException(status_code=404, detail="Not found")
    try:
        account_id = create_account(conn, req.username, req.password)
    except ValueError as error:
        raise HTTPException(status_code=400, detail="Could not create this account") from error
    row = conn.execute("SELECT * FROM annotators WHERE id = ?", (account_id,)).fetchone()
    return _session_response(conn, row)


@router.post("/signin")
def signin(req: SigninRequest, request: Request, conn: sqlite3.Connection = Depends(get_db)):
    client = request.client.host if request.client else "unknown"
    if not (_per_client.allow(client) and _per_account.allow(f"{client}|{req.username.lower()}")):
        raise HTTPException(status_code=429, detail="Too many sign-in attempts; try again in a few minutes")

    row = conn.execute("SELECT * FROM annotators WHERE username = ?", (req.username,)).fetchone()
    if row is None:
        burn_dummy_hash(req.password)
    valid = row is not None and verify_password(req.password, row["password_hash"], row["password_salt"],
                                                row["pw_iterations"])
    if not valid or not row["is_active"]:
        log.info("Failed sign-in for %r from %s", req.username, client)
        raise HTTPException(status_code=401, detail="Invalid username or password")

    if row["pw_iterations"] < PBKDF2_ITERATIONS:
        digest, salt = hash_password(req.password)
        with transaction(conn):
            conn.execute("UPDATE annotators SET password_hash = ?, password_salt = ?, pw_iterations = ? WHERE id = ?",
                         (digest, salt, PBKDF2_ITERATIONS, row["id"]))
    _per_account.reset(f"{client}|{req.username.lower()}")
    return _session_response(conn, row)


@router.post("/signout")
def signout(authorization: str | None = Header(None), conn: sqlite3.Connection = Depends(get_db)):
    if authorization and authorization.startswith("Bearer "):
        conn.execute("DELETE FROM sessions WHERE token_sha256 = ?", (token_digest(authorization[7:]),))
    return {"success": True}


@router.get("/me")
def me(user: dict = Depends(require_user), conn: sqlite3.Connection = Depends(get_db)):
    return {"annotator": user, "assignments": assigned_queries(conn, user["id"])}
