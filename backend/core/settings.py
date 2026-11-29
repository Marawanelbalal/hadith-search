"""Runtime settings, read once from the environment and validated at startup."""
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from config.paths import BACKEND_DIR, DATA_DIR, DB_PATH

APP_MODES = ('annotation', 'search', 'research')


@dataclass(frozen=True)
class Settings:
    app_mode: str
    cors_origins: tuple[str, ...]
    corpus_db_path: Path
    app_db_path: Path
    static_dir: Path | None
    session_ttl_hours: int
    allow_signup: bool
    max_upload_mb: int
    max_query_chars: int
    log_level: str


def _flag(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ('1', 'true', 'yes', 'on')


def _int(name: str, default: int) -> int:
    value = os.environ.get(name)
    if value is None or not value.strip():
        return default
    try:
        number = int(value)
    except ValueError as error:
        raise RuntimeError(f'{name} must be an integer, got {value!r}') from error
    if number <= 0:
        raise RuntimeError(f'{name} must be positive, got {number}')
    return number


def _static_dir() -> Path | None:
    configured = os.environ.get('STATIC_DIR')
    candidates = [Path(configured)] if configured else []
    candidates += [BACKEND_DIR.parent / 'static', BACKEND_DIR.parent / 'frontend' / 'dist']
    for candidate in candidates:
        if candidate.is_dir():
            return candidate.resolve()
    return None


@lru_cache
def get_settings() -> Settings:
    app_mode = os.environ.get('APP_MODE', 'search').strip()
    if app_mode not in APP_MODES:
        raise RuntimeError(f'APP_MODE must be one of {APP_MODES}, got {app_mode!r}')
    origins = os.environ.get('CORS_ORIGINS', 'http://localhost:5173')
    return Settings(
        app_mode=app_mode,
        cors_origins=tuple(o.strip() for o in origins.split(',') if o.strip()),
        corpus_db_path=Path(os.environ.get('CORPUS_DB_PATH', DB_PATH)),
        app_db_path=Path(os.environ.get('APP_DB_PATH', DATA_DIR / 'app.db')),
        static_dir=_static_dir(),
        session_ttl_hours=_int('SESSION_TTL_HOURS', 72),
        allow_signup=_flag('ALLOW_SIGNUP', False),
        max_upload_mb=_int('MAX_UPLOAD_MB', 50),
        max_query_chars=_int('MAX_QUERY_CHARS', 500),
        log_level=os.environ.get('LOG_LEVEL', 'INFO').upper(),
    )
