# Agent and contributor notes

## Repository rules

- The repository is public. Keep `backend/data/` and other git-ignored working files local.
  Publish selected, compact research datasets and results under `docs/research/`. Keep credentials,
  application databases, annotator identities and notes, raw judge requests, and large artifacts out
  of Git. Tests use synthetic fixtures only.
- Commits carry no AI-assistant attribution or `Co-Authored-By` trailers.
- Docs change in the same commit as the behaviour they describe (`docs/`).
- Schema changes are new numbered files in `backend/core/migrations/`; never edit an applied one.
- Checks before committing: `cd backend && python -m pytest`; `cd frontend && npm run check`.

## Deployment facts

| Fact | Value |
| --- | --- |
| Hosting | Dokploy on the shared VPS (Traefik terminates TLS) |
| VPS capacity | 16 GB RAM, about 8 GB normally in use; CPU core count: record it here before resource-heavy changes |
| Deployment mode | Normal recreate deploys. No blue-green without measured headroom and written approval |
| App type | Single Dockerfile application |
| Build context / Dockerfile | Context `.`, Dockerfile `./Dockerfile`; build arg `INSTALL_SEARCH=0` (annotation/admin) or `1` (search) |
| Container port | 8000 |
| Health endpoint | `GET /healthz` returns 200 `{"status": "ok", "mode": ..., "schema": <latest migration>}`; the image has a Docker `HEALTHCHECK` on it |
| Persistent state | Named volume mounted at `/app/backend/data`: `app.db` (accounts, research data, labels; precious), `hadiths.db` (corpus; rebuildable), search indexes |
| Backups | `python manage.py backup --to /app/backend/data/backups/app-<date>.db` (online, consistent); copy off the host on a schedule. Restore: stop the app, put the copy in place as `app.db`, start |
| Migrations | Run by the entrypoint before uvicorn starts (`manage.py migrate`); forward-only, append-only |
| Runtime configuration | Dokploy environment settings (`APP_MODE`, `SESSION_TTL_HOURS`, `CORS_ORIGINS`, `MAX_UPLOAD_MB`, `LOG_LEVEL`, ...); validated at start. The frontend is same-origin, so it needs no runtime config |
| Rollback | Redeploy the previous image. Migrations only add tables/columns, so an older image keeps working with a newer `app.db` unless a release note says otherwise |
| Expected memory | Annotation mode about 100–200 MB; search mode about 2.5 GB |

See `docs/DEPLOYMENT.md` for the step-by-step procedure.
