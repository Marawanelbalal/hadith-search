"""Password hashing, session tokens and sign-in rate limiting."""
import hashlib
import secrets
import threading
import time
from collections import deque

PBKDF2_ITERATIONS = 600_000
_DUMMY_SALT = secrets.token_hex(16)


def hash_password(password: str, salt: str | None = None, iterations: int = PBKDF2_ITERATIONS) -> tuple[str, str]:
    salt = salt or secrets.token_hex(16)
    key = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt.encode('utf-8'), iterations)
    return key.hex(), salt


def verify_password(password: str, stored_hash: str, salt: str, iterations: int) -> bool:
    key, _ = hash_password(password, salt, iterations)
    return secrets.compare_digest(key, stored_hash)


def burn_dummy_hash(password: str) -> None:
    """Spend the same time as a real check, so unknown usernames are not revealed by timing."""
    hash_password(password, _DUMMY_SALT)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_digest(token: str) -> str:
    """Sessions store only this digest, so a leaked database does not leak live tokens."""
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


class RateLimiter:
    """In-process sliding-window limiter (one container, so no shared store is needed)."""

    def __init__(self, limit: int, window_seconds: float, max_keys: int = 10_000):
        self.limit = limit
        self.window = window_seconds
        self.max_keys = max_keys
        self._hits: dict[str, deque] = {}
        self._lock = threading.Lock()

    def _sweep(self, now: float) -> None:
        """Drop keys whose hits have all aged out, so one-off keys don't accumulate."""
        for key in [k for k, hits in self._hits.items() if not hits or now - hits[-1] > self.window]:
            del self._hits[key]

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            if key not in self._hits and len(self._hits) >= self.max_keys:
                self._sweep(now)
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] > self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            return True

    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)
