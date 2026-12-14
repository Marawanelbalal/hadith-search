# Development

## Backend

```bash
python -m venv venv
venv\Scripts\pip install -r requirements-dev.txt      # app + test dependencies
cd backend
..\venv\Scripts\python manage.py migrate               # creates data/app.db
..\venv\Scripts\python manage.py create-user <you> --role admin
set APP_MODE=annotation                                 # or search / research (loads indexes and models)
..\venv\Scripts\uvicorn main:app --reload --port 8000
```

- `APP_MODE=annotation` starts in seconds without the retrieval models; `search` and `research`
  need the embeddings and indexes in `backend/data` (see `docs/DEPLOYMENT.md`).
- The corpus `backend/data/hadiths.db` is opened read-only. Application data (accounts, labels,
  research data) lives in `backend/data/app.db`, created by migrations in `backend/core/migrations/`.
  Add a schema change as a new numbered file; never edit one that has been applied.
- Tests: `cd backend && ..\venv\Scripts\python -m pytest`. They build throwaway databases and
  never touch `backend/data`, and they pass with only `requirements-base.txt` installed (as in CI).
- Lint: `ruff check` from the repository root (config in `pyproject.toml`).

## Hooks and CI

`pip install pre-commit && pre-commit install` runs ruff, eslint, hadolint and gitleaks before each
commit (`.pre-commit-config.yaml`). CI (`.github/workflows/ci.yml`) runs the same checks plus the test
suites and a slim image build; see `docs/DEPLOYMENT.md` §7.

## Frontend

```bash
cd frontend
npm.cmd install
npm.cmd run dev        # http://localhost:5173; API calls are proxied to http://localhost:8000
npm.cmd run check      # lint + tests + typecheck + production build
```

- No environment variables are needed for local work. `frontend/.env.example` lists the two that
  exist: `VITE_API_BASE_URL` (baked into a production build; empty means same origin) and
  `VITE_BACKEND_URL` (where the dev server proxies API calls).
- Pages live under `/user/...` and `/dev/...`; backend API paths (`/auth`, `/admin`, `/annotate`, ...)
  are proxied, so the two never collide.
- `src/api/client.ts` is the request helper for new code: it adds the sign-in token, throws
  `ApiError` (with `status` and the server's `detail`) instead of returning empty values, and
  `src/api/errors.ts` turns errors into translated messages.
- Route guards (`RequireAuth`, `RequireAdmin` in `src/components/RouteGuards.tsx`) hide pages in
  the UI; the backend enforces the same rules on every endpoint.
- Every new user-facing string goes into both `src/i18n/translations/en.ts` and `ar.ts`.
- Tests use Vitest and Testing Library (`*.test.ts(x)` next to the code).

## Research files

`backend/data/` holds local working files and is git-ignored. Selected public exports, including
benchmark queries and scores, live in [`docs/research/`](research/arabic-benchmark/). Keep the full
corpus, embeddings, databases, raw request logs, and annotator identities and notes out of Git.
Tests use synthetic data only.
