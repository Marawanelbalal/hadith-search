import logging
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from core.db import connect, connect_corpus
from core.deps import require_admin
from core.migrate import current_version, migrate
from core.settings import get_settings

settings = get_settings()
logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("hadith")

STATIC_DIR = str(settings.static_dir) if settings.static_dir else None
# Unknown paths under these prefixes are API misses, never the single-page app.
API_PREFIXES = ("auth", "annotate", "annotation", "kv-pairs", "search", "benchmark", "hadith", "admin", "healthz",
                "api")


def _preload_search_data() -> None:
    from scripts.retrieval.loading import (
        get_arabic_inverted_index,
        get_document_lengths,
        get_english_inverted_index,
        get_hadith_ids,
        get_hadiths_df,
    )
    for name, loader in (("English inverted index", get_english_inverted_index),
                         ("Arabic inverted index", get_arabic_inverted_index),
                         ("Document lengths", get_document_lengths),
                         ("Hadith IDs", get_hadith_ids),
                         ("Hadiths DataFrame", get_hadiths_df)):
        log.info("Loading %s", name)
        loader()
    from scripts.retrieval.loading import ENGLISH_MISALIGNED, english_embeddings_aligned
    if not english_embeddings_aligned():
        log.warning("%s; English dense search will answer 503 until they are rebuilt", ENGLISH_MISALIGNED)
    if settings.app_mode == "research":
        from scripts.retrieval.loading import get_arabic_model, get_model
        log.info("Loading E5 model (research mode)")
        get_model()
        log.info("Loading QulBERT model (research mode)")
        get_arabic_model()


@asynccontextmanager
async def lifespan(app: FastAPI):
    applied = migrate()
    if applied:
        log.info("Applied migrations: %s", ", ".join(applied))
    if settings.app_mode == "annotation":
        log.info("APP_MODE=annotation: skipping model/index preload")
    else:
        _preload_search_data()
    log.info("Serving frontend from %s", STATIC_DIR or "nowhere (no build found)")
    yield


app = FastAPI(lifespan=lifespan)

if settings.cors_origins:
    # Auth uses a bearer header, not cookies, so credentials are never needed.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; "
        "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    ),
}


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    for name, value in _SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    return response


@app.exception_handler(Exception)
async def unhandled_error(request: Request, error: Exception):
    log.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


from routers.admin import router as admin_router  # noqa: E402
from routers.admin_rounds import router as admin_rounds_router  # noqa: E402
from routers.annotate import router as annotate_router  # noqa: E402
from routers.auth import router as auth_router  # noqa: E402
from routers.kv_pairs import router as kv_pairs_router  # noqa: E402
from routers.research import router as research_router  # noqa: E402

app.include_router(research_router)  # before admin_router's catch-alls; /admin/benchmark is its own prefix
app.include_router(admin_router)
app.include_router(admin_rounds_router)
app.include_router(annotate_router)
app.include_router(auth_router)
app.include_router(kv_pairs_router)

if settings.app_mode != "annotation":
    from routers.search import router as search_router  # noqa: E402
    app.include_router(search_router)


@app.get("/healthz")
def healthz():
    conn = connect()
    try:
        version = current_version(conn)
    finally:
        conn.close()
    return {"status": "ok", "mode": settings.app_mode, "schema": version}


# In annotation mode the hadith endpoints are admin-only, so they cannot be used to look up
# the metadata the blinded annotation view withholds.
_hadith_guard = [Depends(require_admin)] if settings.app_mode == "annotation" else []


def _hadith_row(sql: str, params: tuple = ()) -> dict:
    conn = connect_corpus()
    try:
        row = conn.execute(sql, params).fetchone()
    finally:
        conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="Hadith not found")
    return dict(row)


@app.get("/hadith/random", dependencies=_hadith_guard)
def get_random_hadith():
    return _hadith_row("SELECT * FROM hadiths ORDER BY RANDOM() LIMIT 1")


@app.get("/hadith/{hadith_id}", dependencies=_hadith_guard)
def get_hadith(hadith_id: int):
    return _hadith_row("SELECT * FROM hadiths WHERE id = ?", (hadith_id,))


if STATIC_DIR:
    assets_dir = os.path.join(STATIC_DIR, "assets")
    if os.path.isdir(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    _STATIC_ROOT = os.path.realpath(STATIC_DIR)

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        if full_path.split("/", 1)[0] in API_PREFIXES:
            return JSONResponse(status_code=404, content={"detail": "Not found"})
        candidate = os.path.realpath(os.path.join(_STATIC_ROOT, full_path))
        # Serve only files inside the build directory; anything that escapes it gets the app shell.
        try:
            inside = os.path.commonpath([candidate, _STATIC_ROOT]) == _STATIC_ROOT
        except ValueError:  # different drives on Windows
            inside = False
        if full_path and inside and os.path.isfile(candidate):
            return FileResponse(candidate)
        return FileResponse(os.path.join(_STATIC_ROOT, "index.html"))
