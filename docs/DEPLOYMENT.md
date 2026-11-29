# Deployment (Dokploy + Traefik)

One Docker image serves the API and the built frontend on port 8000. Two configurations:

| Configuration | Build arg | `APP_MODE` | What runs | Memory |
| --- | --- | --- | --- | --- |
| Annotation and admin (default) | `INSTALL_SEARCH=0` | `annotation` | Accounts, admin dashboard, ingestion, validation rounds | ~100–200 MB |
| Search | `INSTALL_SEARCH=1` | `search` (lazy model load) or `research` (eager) | Everything above plus the retrieval endpoints | ~2.5 GB |

Deployment facts (port, health endpoint, volume, rollback) are also kept in `AGENTS.md`.
Use normal (recreate) deploys; do not enable blue-green on the shared VPS.

## 1. Environment variables

Set them in Dokploy's **Environment** settings; never commit them.

| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_MODE` | `annotation` in the image | `annotation`, `search` or `research`. Invalid values stop the app at start |
| `SESSION_TTL_HOURS` | `72` | Sign-in sessions end after this many hours without activity |
| `ALLOW_SIGNUP` | `false` | Re-enable open self-signup. Normally the admin creates accounts |
| `MAX_UPLOAD_MB` | `50` | Upload limit for admin ingestion (keep the proxy limit at least this high) |
| `CORS_ORIGINS` | `http://localhost:5173` | Only needed if a frontend on another origin calls the API |
| `LOG_LEVEL` | `INFO` | Python logging level |
| `FORWARDED_ALLOW_IPS` | `*` | Proxies whose `X-Forwarded-*` headers are trusted. `*` is fine when the container is reachable only through Traefik |
| `APP_DB_PATH` / `CORPUS_DB_PATH` | `backend/data/app.db` / `backend/data/hadiths.db` | Database locations (normally left alone) |
| `JINA_API_KEY2` | — | Search mode only: Jina reranker for the cross-encoder pipelines |
| `FINETUNED_ADAPTER_PATH` | — | Search mode only: LoRA adapter directory to merge into E5 |

The offline research scripts read their own variables (LLM endpoints, fine-tuning settings); they are not
used by the deployed app.

## 2. Create the Dokploy application

1. **Application → Dockerfile**: repository connected, build context `.`, Dockerfile `./Dockerfile`.
2. **Build arguments**: `INSTALL_SEARCH=0` for the annotation/admin deployment.
3. **Environment**: at least `APP_MODE=annotation`; add the others from section 1 as needed.
4. **Port**: container port `8000`.
5. **Volume**: a named volume (e.g. `hadith-data`) mounted at `/app/backend/data`.
6. **Domain**: add the domain with HTTPS; Traefik terminates TLS. If uploads are larger than Traefik's
   default body limit, raise it to at least `MAX_UPLOAD_MB`.
7. **Deploy.** The entrypoint checks that the volume is writable, runs the database migrations, then starts
   uvicorn. Docker's health check polls `GET /healthz`; the deploy is good when it reports healthy and
   `/healthz` shows the latest schema version.

The container runs as uid `10001`. A volume created by an older image that ran as root needs a one-time
ownership fix, which the entrypoint asks for explicitly:

```bash
docker run --rm -v hadith-data:/data alpine chown -R 10001:10001 /data
```

## 3. First start

```bash
# The corpus (read-only for the app): copy it onto the volume once.
docker cp hadiths.db <container>:/app/backend/data/hadiths.db

# Accounts
docker exec -it <container> python manage.py create-user <admin-name> --role admin
docker exec -it <container> python manage.py create-user <annotator-name>     # or use Admin → Accounts
```

Everything else is loaded through **Admin → Ingest data** (or `manage.py ingest`, see `docs/INGESTION.md`):
queries and rubrics, pools, LLM judgments, system runs and validation samples. A validation sample creates
a draft round; assign it to annotators and open it from **Admin → Validation rounds**.

## 4. Backups and restore

`app.db` holds accounts and every human label; it is the one file that cannot be rebuilt.

```bash
# Consistent online copy (safe while the app runs; never copy app.db itself while it is in use)
docker exec <container> python manage.py backup --to /app/backend/data/backups/app-$(date +%F).db
```

Run this on a schedule (a Dokploy scheduled task or a host cron calling `docker exec`), keep a rotation,
and copy the backups off the server.

Restore drill (do it once before the pilot):

1. Stop the application in Dokploy.
2. Copy the backup into the volume as `/app/backend/data/app.db` (remove any `app.db-wal`/`app.db-shm`).
3. Start the application; `/healthz` must report healthy and the admin overview must show the expected counts.

## 5. Search deployment

Build with `INSTALL_SEARCH=1` and set `APP_MODE=search` (or `research`). Upload the retrieval files to the
volume: `english_embeddings.npy` with its `hadith_ids.npy`, `embeddings/qulbert/` (`arabic_embeddings.npy`,
`hadith_ids.npy`, `metadata.json`), `english_inverted_index.pkl`, `arabic_inverted_index.pkl` and
`document_lengths.pkl`. The entrypoint lists any that are missing. Plan for about 2.5 GB of memory and check
the VPS headroom first; `research` mode also loads the E5 and QulBERT models at start.

If the English embeddings were built for a different corpus order, the log says so at start and English
dense search (`/search/final-pipeline` and the semantic systems) answers 503 until they are rebuilt; sparse
search keeps working.

## 6. Troubleshooting

| Symptom | Check |
| --- | --- |
| Container exits at start | `docker logs`: an invalid `APP_MODE`, a non-writable volume, or a failed migration is reported there |
| Health check failing | `curl http://127.0.0.1:8000/healthz` inside the container; the app may still be migrating |
| Sign-in always fails with 429 | Too many attempts from one client; wait five minutes. Behind a proxy, make sure `FORWARDED_ALLOW_IPS` lets the real client IP through |
| Ingestion fails with 413 | Raise `MAX_UPLOAD_MB` and Traefik's body limit together |
| "hadith_id is not in the corpus" during ingestion | The uploaded `hadiths.db` is a different corpus build from the one the data was generated against |

## 7. Continuous integration

`.github/workflows/ci.yml` runs on every push and pull request: ruff and pytest on the base install, the
frontend `npm run check`, hadolint, a `INSTALL_SEARCH=0` image build that must answer `/healthz` and run as
uid 10001, and gitleaks. It needs no `backend/data`. Deploy only commits whose CI run is green.
