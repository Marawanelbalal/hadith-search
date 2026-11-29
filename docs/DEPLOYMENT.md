# Deployment Guide — Dokploy with Explicit intfloat/multilingual-e5-large Controls

> **Scope**: Full env var reference (frontend + backend), Dokploy deployment with explicit E5 model on/off controls.
>
> **Status**: this guide describes the current single-container deployment. It will be
> rewritten when the annotation platform moves to admin-created accounts, a separate
> application database and DB-backed ingestion. Use normal (recreate/rolling) Dokploy
> deploys, not blue-green.

---

## Table of Contents

1. [Environment Variables — Complete Reference](#1-environment-variables--complete-reference)
2. [Dokploy Deployment Modes](#2-dokploy-deployment-modes)
3. [Step-by-Step: Deploy on Dokploy](#3-step-by-step--deploy-on-dokploy)
4. [Explicit E5 On/Off Controls](#4-explicit-e5-onoff-controls)
5. [Data Volume Setup](#5-data-volume-setup)
6. [Troubleshooting](#6-troubleshooting)

---

## 1. Environment Variables — Complete Reference

### 1.1 Backend runtime / deployment vars

| Variable | Default | Required? | Description |
|----------|---------|-----------|-------------|
| `APP_MODE` | `search` | No | Controls model/index loading: `annotation` = skip E5/index, `search` = lazy E5, `research` = eager E5 |
| `CORS_ORIGINS` | `http://localhost:5173,...` | No | Comma-separated origins or `*`. `*` disables credentials (no auth headers). For annotation platform, use explicit origins. |
| `STATIC_DIR` | (auto-detected) | No | Path to frontend build. Auto-resolved: checks env → `../static` → `../frontend/dist` |
| `JINA_API_KEY2` | (none) | Only for cross-encoder | Jina API key for `jina-reranker-v3` cross-encoder reranking. Required for `BM25_CROSS_ENCODER` and `FINAL_PIPELINE` systems. (The code currently reads `JINA_API_KEY2`; it will be renamed to `JINA_API_KEY`.) |
| `FINETUNED_ADAPTER_PATH` | (none) | No | Path to LoRA adapter directory (e.g., `/app/backend/data/finetuned/combined`). When set, base E5 loads + merges adapter. Leave unset for baseline E5. |
| `APP_DB_PATH` | `backend/data/app.db` | No | Application database (accounts, sessions, labels, KV pairs). Created and migrated at startup. |
| `CORPUS_DB_PATH` | `backend/data/hadiths.db` | No | Hadith corpus, opened read-only |
| `SESSION_TTL_HOURS` | `72` | No | Sign-in sessions expire after this many hours without activity |
| `ALLOW_SIGNUP` | `false` | No | Re-enable open self-signup. Normally accounts are created with `manage.py create-user`. |
| `MAX_UPLOAD_MB` | `50` | No | Upload size limit for admin ingestion |
| `LOG_LEVEL` | `INFO` | No | Python logging level |
| `PYTHONPATH` | `/app/backend` | No (set in Dockerfile) | Python module resolution path |
| `PYTHONUNBUFFERED` | `1` | No (set in Dockerfile) | Ensures print statements appear in container logs |

### 1.2 LLM grader vars (for offline pipeline, not runtime)

| Variable | Default | Required? | Description |
|----------|---------|-----------|-------------|
| `LLM_API_BASE` | `http://localhost:11434/v1` | No | OpenAI-compatible API base URL. Works with OpenAI, Ollama, Together, vLLM, etc. |
| `LLM_API_KEY` | (empty) | No | Bearer token for LLM API. Empty = no auth header sent (for local Ollama). |
| `LLM_MODEL` | `gpt-4o-mini` | No | Model name to pass to the API |
| `LLM_MAX_WORKERS` | `5` | No | Thread pool size for concurrent grading |
| `LLM_MAX_RETRIES` | `3` | No | Max retry attempts per LLM call |
| `LLM_TIMEOUT` | `30` | No | Request timeout in seconds (grader); `60` for KV generator |

### 1.3 KV generator vars (for offline pipeline)

| Variable | Default | Description |
|----------|---------|-------------|
| `KV_PAIRS_PER_TOPIC` | `100` | Number of concept-entity pairs to generate per topic (10 topics = 1000 total) |
| `KV_BATCH_SIZE` | `20` | Pairs per LLM request |

### 1.4 Fine-tuning vars (for offline pipeline)

| Variable | Default | Description |
|----------|---------|-------------|
| `LORA_R` | `16` | LoRA rank |
| `LORA_ALPHA` | `32` | LoRA alpha (scaling factor) |
| `LORA_DROPOUT` | `0.1` | LoRA dropout rate |
| `FINETUNE_BATCH_SIZE` | `16` | Training batch size |
| `FINETUNE_LR` | `2e-5` | Learning rate |
| `FINETUNE_EPOCHS` | `20` | Max training epochs |
| `FINETUNE_PATIENCE` | `3` | Early stopping patience (epochs without improvement) |
| `FINETUNE_VAL_SPLIT` | `0.15` | Validation set fraction |
| `MNRL_TEMPERATURE` | `0.05` | Temperature for MNRL loss |
| `FINETUNE_SEED` | `42` | Random seed for reproducibility |

### 1.5 Frontend build/runtime var

| Variable | Default | Required? | Description |
|----------|---------|-----------|-------------|
| `VITE_API_BASE_URL` | (empty) | No | API base URL. Empty = same-origin (frontend and backend served from same container). Set only if frontend is deployed separately. |

**Usage**: In `frontend/src/api/config.ts`:
```typescript
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '';
```

When empty, all API calls use relative paths (e.g., `/search` instead of `http://localhost:8000/search`). This works when FastAPI serves the SPA from the same origin.

---

## 2. Dokploy Deployment Modes

The `APP_MODE` env var gives you three deployment profiles:

### Mode 1: Annotation-Only (E5 OFF)

```
APP_MODE=annotation
```

- E5 model: **NOT loaded**
- Inverted indexes: **NOT loaded**
- Embeddings: **NOT loaded**
- RAM usage: ~200MB
- Startup time: ~2 seconds
- Use case: Annotators labeling hadiths. Needs `hadiths.db`, `qrels/pooling.json` and `qrels/INFO.md` (per-query rubrics).

### Mode 2: Search with Baseline E5 (E5 ON, lazy)

```
APP_MODE=search
# Do NOT set FINETUNED_ADAPTER_PATH
```

- E5 model: **Lazy-loaded** on first search request
- Inverted indexes: **Loaded at startup**
- Embeddings: **Loaded at startup** (via LRU cache on first access)
- RAM usage: ~2.5GB after first search
- Startup time: ~5 seconds (indexes only)
- First search: ~30 seconds (E5 download + load)
- Use case: Production search with baseline (non-fine-tuned) E5

### Mode 3: Research with Baseline E5 (E5 ON, eager)

```
APP_MODE=research
# Do NOT set FINETUNED_ADAPTER_PATH
```

- E5 model: **Eagerly loaded at startup**
- Inverted indexes: **Loaded at startup**
- Embeddings: **Loaded at startup**
- RAM usage: ~2.5GB at startup
- Startup time: ~35 seconds
- Use case: Running evaluations, benchmarks, or when you want everything ready immediately

### Mode 4: Search with Fine-Tuned E5 (E5 ON + LoRA)

```
APP_MODE=search  # or research
FINETUNED_ADAPTER_PATH=/app/backend/data/finetuned/combined
```

- E5 model: **Baseline + LoRA adapter merged** at load time
- Everything else same as Mode 2 or 3
- RAM usage: ~2.5GB (adapter is merged, not additional)
- Use case: Production search with fine-tuned model

---

## 3. Step-by-Step: Deploy on Dokploy

### Prerequisites

- A Dokploy server with Docker support
- Your Git repository connected to Dokploy
- Data files ready to upload (see [Section 5](#5-data-volume-setup))

### Step 1: Connect Repository

1. In Dokploy, create a new application
2. Connect your Git repository
3. Set build type to **Dockerfile**
4. Set Dockerfile path to `./Dockerfile`

### Step 2: Configure Environment Variables

In Dokploy's environment variables section, set:

**For annotation-only deployment (E5 OFF):**
```
APP_MODE=annotation
CORS_ORIGINS=https://your-domain.com
```

**For search deployment (baseline E5):**
```
APP_MODE=search
CORS_ORIGINS=https://your-domain.com
JINA_API_KEY2=your_jina_key_here
```

**For search deployment (fine-tuned E5):**
```
APP_MODE=search
CORS_ORIGINS=https://your-domain.com
JINA_API_KEY2=your_jina_key_here
FINETUNED_ADAPTER_PATH=/app/backend/data/finetuned/combined
```

### Step 3: Configure Port

Set the exposed port to `8000` (matching `Dockerfile` `EXPOSE 8000` and `docker-compose.yml`).

### Step 4: Configure Persistent Volume

Mount a persistent volume at `/app/backend/data`. This is where all data files live.

In Dokploy:
- Volume name: `hadith-data`
- Mount path: `/app/backend/data`

### Step 5: Build & Deploy

1. Trigger the build in Dokploy
2. The Docker build will:
   - Build the React frontend with `npx vite build`
   - Install CPU-only PyTorch
   - Install all Python dependencies
   - Pre-download NLTK data + camel_tools MLE data
   - Copy backend code + frontend build into the image
3. The container will start with `docker-entrypoint.sh` which:
   - Checks for required data files
   - Prints `APP_MODE`
   - Starts uvicorn on port 8000

### Step 6: Upload Data Files

After the container is running, upload data files to the volume:

```bash
# Copy files into the running container
docker cp hadiths.db hadith-search:/app/backend/data/hadiths.db
docker cp qrels/ hadith-search:/app/backend/data/qrels/   # pooling.json + INFO.md

# For search mode, also upload:
docker cp english_embeddings.npy hadith-search:/app/backend/data/
docker cp arabic_embeddings.npy hadith-search:/app/backend/data/
docker cp english_inverted_index.pkl hadith-search:/app/backend/data/
docker cp arabic_inverted_index.pkl hadith-search:/app/backend/data/
docker cp document_lengths.pkl hadith-search:/app/backend/data/
docker cp hadith_ids.npy hadith-search:/app/backend/data/

# For fine-tuned mode, also upload:
docker cp -r finetuned/ hadith-search:/app/backend/data/finetuned/
```

### Step 7: Restart Container

After uploading data files, restart the container so the entrypoint re-checks files and the app re-initializes:

```bash
docker restart hadith-search
```

### Step 8: Create the First Admin

Migrations run automatically on start (`/healthz` reports the applied schema version). Accounts
are created from the command line inside the container:

```bash
docker exec -it hadith-search python manage.py create-user <admin-name> --role admin
docker exec -it hadith-search python manage.py create-user <annotator-name>
docker exec -it hadith-search python manage.py backup --to /app/backend/data/backups/app-$(date +%F).db
```

Back up `app.db` with `manage.py backup` (a consistent online copy), not by copying the file while
the app runs.

---

## 4. Explicit E5 On/Off Controls

### Turning E5 OFF (lightweight deployment)

**Scenario**: You want to run the annotation platform without loading the 560M-parameter E5 model.

**Steps**:
1. Set `APP_MODE=annotation` in Dokploy env vars
2. Do NOT set `FINETUNED_ADAPTER_PATH`
3. Do NOT upload embedding/index files (only `hadiths.db` and `qrels/`)
4. Restart container

**Result**: Container starts in ~2 seconds, uses ~200MB RAM. No E5 model loaded. Search endpoints will fail (they need E5), but annotation endpoints work perfectly.

### Turning E5 ON (baseline)

**Scenario**: You want search functionality with the pretrained E5 model.

**Steps**:
1. Set `APP_MODE=search` (lazy) or `APP_MODE=research` (eager) in Dokploy env vars
2. Do NOT set `FINETUNED_ADAPTER_PATH`
3. Upload all data files including embeddings and indexes
4. Restart container

**Result**: Container starts, loads indexes immediately. On first search request (if `search` mode) or at startup (if `research` mode), E5 model downloads from HuggingFace Hub (~2GB) and loads into memory.

### Turning Fine-Tuned E5 ON

**Scenario**: You want search functionality with a fine-tuned LoRA adapter.

**Steps**:
1. Set `APP_MODE=search` or `APP_MODE=research` in Dokploy env vars
2. Set `FINETUNED_ADAPTER_PATH=/app/backend/data/finetuned/combined` (or `triplet` or `kv_pairs`)
3. Upload the adapter directory to the volume
4. Restart container

**Result**: When `get_model()` is called, it:
1. Loads `intfloat/multilingual-e5-large` from HuggingFace
2. Loads LoRA adapter from `FINETUNED_ADAPTER_PATH` via `PeftModel.from_pretrained()`
3. Merges adapter weights into base model via `merge_and_unload()`
4. The merged model is used for all E5-dependent retrieval

### Switching Between Modes at Runtime

To switch modes, update the env vars in Dokploy and restart the container:

| From | To | Action |
|------|-----|--------|
| annotation | search (baseline) | Set `APP_MODE=search`, upload embeddings/indexes, restart |
| search (baseline) | search (fine-tuned) | Set `FINETUNED_ADAPTER_PATH`, upload adapter, restart |
| search (fine-tuned) | search (baseline) | Remove `FINETUNED_ADAPTER_PATH`, restart |
| search (any) | annotation | Set `APP_MODE=annotation`, restart (embeddings can stay on volume but won't be loaded) |

### Quick Reference Table

| Configuration | `APP_MODE` | `FINETUNED_ADAPTER_PATH` | E5 loaded? | Fine-tuned? | RAM |
|---------------|------------|--------------------------|------------|-------------|-----|
| Annotation only | `annotation` | (not set) | No | No | ~200MB |
| Search (baseline, lazy) | `search` | (not set) | Yes (lazy) | No | ~2.5GB |
| Search (baseline, eager) | `research` | (not set) | Yes (eager) | No | ~2.5GB |
| Search (fine-tuned, lazy) | `search` | `/app/backend/data/finetuned/{mode}` | Yes (lazy) | Yes | ~2.5GB |
| Search (fine-tuned, eager) | `research` | `/app/backend/data/finetuned/{mode}` | Yes (eager) | Yes | ~2.5GB |

---

## 5. Data Volume Setup

### Required files (all modes)

| File | Purpose |
|------|---------|
| `hadiths.db` | LK-native bilingual matn-complete SQLite database + annotation/KV tables |
| `qrels/pooling.json` | Benchmark queries and candidate pool for annotation |
| `qrels/INFO.md` | Per-query grading rubrics shown to annotators |

### Required files (search/research modes only)

| File | Purpose | Size |
|------|---------|------|
| `english_embeddings.npy` | E5 embeddings for English hadith texts | ~140MB |
| `arabic_embeddings.npy` | E5 embeddings for Arabic hadith texts | ~140MB |
| `hadith_ids.npy` | Hadith IDs aligned with embeddings | ~270KB |
| `english_inverted_index.pkl` | BM25/TF-IDF index (English) | ~50MB |
| `arabic_inverted_index.pkl` | BM25/TF-IDF index (Arabic) | ~50MB |
| `document_lengths.pkl` | Per-hadith lengths [ar_len, en_len] | ~500KB |

### Optional files (fine-tuned mode only)

| File | Purpose |
|------|---------|
| `finetuned/triplet/` | LoRA adapter trained on LLM-graded qrels |
| `finetuned/kv_pairs/` | LoRA adapter trained on verified KV pairs |
| `finetuned/combined/` | LoRA adapter trained on both datasets |

Each adapter directory contains:
- `adapter_config.json` — LoRA configuration
- `adapter_model.safetensors` — adapter weights
- `training_history.json` — training metrics
- Tokenizer files

### Optional files (for benchmark/evaluation endpoints)

| File | Purpose |
|------|---------|
| `qrels_results.json` | Baseline evaluation results |
| `stats_results.json` | Baseline significance tests |
| `finetuned_results_{mode}.json` | Per-mode fine-tuned results |
| `comparison_results.json` | Unified comparison JSON |
| `training_queries.json` | 100 LLM training queries |
| `training_qrels_graded.json` | LLM-graded training qrels |
| `kv_pairs_verified.json` | Verified KV pairs |

### File upload via Dokploy

If Dokploy supports file upload to volumes:
1. Navigate to the application's volume management
2. Upload files to `/app/backend/data/`

Alternatively, use `docker cp` or `scp` into the container/volume.

---

## 6. Troubleshooting

### Container won't start

Check the entrypoint output:
```bash
docker logs hadith-search
```

The entrypoint script prints warnings for missing files. If `APP_MODE=annotation`, missing search files (embeddings, indexes) are OK. If `APP_MODE=search` or `research`, all files must be present.

### E5 model download fails

The E5 model is downloaded from HuggingFace Hub on first load. If the container can't reach HuggingFace:
1. Check network connectivity
2. Consider pre-downloading the model and mounting it as a volume at `~/.cache/huggingface/hub/`
3. Or use a HuggingFace mirror

### camel_tools MLE download fails

The Dockerfile attempts to pre-download camel_tools MLE data during build. If it fails (non-fatal), it will retry at runtime on the first Arabic search. If runtime also fails:
1. Check network connectivity to camel_tools CDN
2. Arabic search will fall back to raw text (no MLE disambiguation)

### CORS errors in browser

If the frontend can't reach the API:
1. Check `CORS_ORIGINS` — it must include the exact origin (scheme + host + port)
2. When the frontend is served by the same container (the default), no CORS is needed; set explicit origins rather than `*`
3. For the annotation platform, use explicit origins: `CORS_ORIGINS=https://your-domain.com`

### Auth not working

Auth uses token-based auth (not cookies). The token is sent in the `Authorization: Bearer <token>` header, so it does not depend on CORS credentials. If auth fails:
1. Check that the request reaches the API origin (see CORS above when the frontend is hosted separately)
2. Check that the frontend is sending the `Authorization` header
3. Check that `hadiths.db` has the `annotators` table (auto-created at startup)

### Search returns empty results

1. Check that embeddings and indexes are uploaded to the volume
2. Check that `APP_MODE` is not `annotation`
3. Check container logs for LRU cache or file-not-found errors
4. If using fine-tuned model, check that `FINETUNED_ADAPTER_PATH` points to a valid adapter directory

### OOM (out of memory)

- E5 model: ~2GB RAM
- Embeddings: ~280MB (2 × LK row count × 1024 × 4 bytes)
- Indexes: ~100MB
- Total for search mode: ~2.5GB
- Minimum recommended: 4GB RAM

### Rebuilding after code changes

```bash
# In Dokploy, trigger a rebuild
# Or manually:
cd /path/to/hadith-search
docker build -t hadith-search .
docker stop hadith-search
docker rm hadith-search
docker run -d --name hadith-search -p 8000:8000 \
  -v hadith-data:/app/backend/data \
  -e APP_MODE=search \
  -e CORS_ORIGINS=https://your-domain.com \
  hadith-search
```
