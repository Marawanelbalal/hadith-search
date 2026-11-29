# Project Wiki — Bilingual Hadith Retrieval System

> Comprehensive reference for any developer or agent working on this project. Read this first before touching any code.

---

## Table of Contents

1. [What This Project Is](#1-what-this-project-is)
2. [Research Goal and Paper Claim](#2-research-goal-and-paper-claim)
3. [Repository Layout](#3-repository-layout)
4. [Data Pipeline — Overview](#4-data-pipeline--overview)
5. [Corpus](#5-corpus)
6. [Preprocessing](#6-preprocessing)
7. [Retrieval Systems](#7-retrieval-systems)
8. [Fine-Tuning](#8-fine-tuning)
9. [Evaluation](#9-evaluation)
10. [Annotation Platform](#10-annotation-platform)
11. [LLM Grading Pipeline](#11-llm-grading-pipeline)
12. [KV Pair Generation](#12-kv-pair-generation)
13. [Backend API](#13-backend-api)
14. [Frontend](#14-frontend)
15. [Deployment](#15-deployment)
16. [Open Questions and Known Issues](#16-open-questions-and-known-issues)
17. [Key Invariants — Never Break These](#17-key-invariants--never-break-these)

---

## 1. What This Project Is

A full-stack bilingual (English + Arabic) hadith information retrieval research system. It serves two purposes simultaneously:

1. **A research platform**: implements and benchmarks 11 retrieval systems, supports human annotation of relevance judgments, runs LLM-based automatic grading, and fine-tunes dense embedding models with LoRA.
2. **A live search tool**: a FastAPI + React web application where users can search hadith in English or Arabic.

The system is built for an academic paper targeting ECIR 2026.

---

## 2. Research Goal and Paper Claim

**Central contribution**: Empirically compare three LoRA fine-tuning strategies for the `intfloat/multilingual-e5-large` dense embedding model on hadith retrieval data, and determine which strategy produces the best retrieval performance.

**Secondary contribution**: The evaluation benchmark itself — 20 bilingual queries with human relevance judgments over the LK Hadith Corpus — is released as a community resource.

**The three fine-tuning strategies** (see `docs/FINE_TUNING.md` for full details):

| Mode | Training signal | Hypothesis |
|------|----------------|------------|
| `triplet` | LLM-graded qrels (query → relevant hadiths) | Standard dense retrieval fine-tuning |
| `kv_pairs` | Verified concept-entity pairs | Domain vocabulary alignment via KV pairs teaches Islamic terminology E5 didn't learn during pretraining |
| `combined` | Both datasets merged | Combining both signals achieves the best of both |

**What the paper does NOT claim**: That any single fine-tuning mode is definitively best — the experiments determine this empirically. The paper reports whichever mode wins and discusses why.

**Baseline**: `intfloat/multilingual-e5-large` pretrained, no fine-tuning.

---

## 3. Repository Layout

```
hadith-search/
├── docs/                         # This documentation folder
│   ├── WIKI.md                   # You are here
│   ├── CORPUS_DECISIONS.md       # All data filtering decisions (paper-ready)
│   ├── FINE_TUNING.md            # Fine-tuning methodology and rationale
│   ├── ARCHITECTURE.md           # System architecture reference
│   └── EVALUATION.md             # Evaluation pipeline and metrics
├── backend/
│   ├── data/                     # All generated artifacts (git-ignored except queries)
│   │   ├── raw/LK-Hadith-Corpus/ # Cloned LK source (git-ignored)
│   │   ├── hadiths.db            # SQLite canonical corpus (git-ignored)
│   │   ├── queries.json          # 20 evaluation queries (committed)
│   │   ├── training_queries.json # 100 training queries (committed)
│   │   ├── dropped_lk_rows.json  # Drop audit (git-ignored, generated)
│   │   └── build_manifest.json   # Build provenance (git-ignored, generated)
│   ├── models/
│   │   └── schemas.py            # Pydantic request/response schemas
│   ├── routers/
│   │   ├── search.py             # /search endpoints
│   │   ├── annotate.py           # /annotate: blinded annotator API
│   │   ├── admin.py              # /admin: accounts, ingestion, catalogue
│   │   ├── admin_rounds.py       # /admin/rounds: assignment, progress, agreement, export
│   │   ├── research.py           # /admin/benchmark: metrics from ingested runs
│   │   ├── auth.py               # /auth endpoints
│   │   └── kv_pairs.py           # /kv-pairs endpoints
│   ├── core/                     # settings, DB access, migrations, security
│   ├── research/                 # ingestion, assignment, agreement, metrics
│   ├── manage.py                 # admin CLI (migrate, users, ingest, backup)
│   ├── scripts/
│   │   ├── build_all.py          # Canonical build orchestrator — run this
│   │   ├── data_creation.py      # LK loader, reconstruction, DB creation
│   │   ├── profile.py            # Read-only corpus audit
│   │   ├── preprocess.py         # Text preprocessing (6 columns)
│   │   ├── build_inverted_index.py  # BM25 sparse index
│   │   ├── build_embeddings.py   # E5 dense embeddings
│   │   ├── pooling.py            # Candidate pool for annotation
│   │   ├── search.py             # All 11 retrieval algorithms
│   │   ├── loading.py            # LRU-cached loaders for indexes/models
│   │   ├── evaluation.py         # IR metrics (P@k, R@k, nDCG@k, AP, MRR)
│   │   ├── full_evaluation.py    # Baseline vs fine-tuned comparison orchestrator
│   │   ├── finetune.py           # LoRA fine-tuning (3 modes)
│   │   ├── finetune_eval.py      # Re-encode + evaluate a fine-tuned adapter
│   │   ├── llm_grader.py         # LLM-based relevance grading
│   │   ├── llm_validation.py     # Kappa/Spearman LLM vs human agreement
│   │   ├── kv_generator.py       # Concept-entity pair generation
│   │   ├── stats_tests.py        # Paired t-test, Wilcoxon, bootstrap CI, LaTeX
│   │   └── pooling.py            # Retrieval pool for annotation
│   ├── database.py               # SQLite annotation/auth/kv table init
│   └── main.py                   # FastAPI app, APP_MODE, lifespan
├── frontend/
│   └── src/
│       ├── pages/                # React page components
│       ├── components/           # Shared UI components
│       ├── api/                  # API client + AuthContext
│       └── i18n/                 # English/Arabic translations
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── docker-entrypoint.sh
```

---

## 4. Data Pipeline — Overview

Run the full pipeline from `backend/`:

```powershell
python scripts\build_all.py --force
```

Skip embeddings and pooling (for local dev):

```powershell
python scripts\build_all.py --force --skip-embeddings
```

**Pipeline steps in order**:

| Step | Script | Input | Output |
|------|--------|-------|--------|
| 1 | `data_creation.py` | LK-Hadith-Corpus CSVs | `hadiths.db`, `dropped_lk_rows.json` |
| 2 | `profile.py` | `hadiths.db` | Console audit report (read-only) |
| 3 | `preprocess.py` | `hadiths.db` | 6 `Preprocessed_*` columns added to DB |
| 4 | `build_inverted_index.py` | `hadiths.db` | `english_inverted_index.pkl`, `arabic_inverted_index.pkl`, `document_lengths.pkl` |
| 5 | `build_embeddings.py` | `hadiths.db` | `english_embeddings.npy`, `arabic_embeddings.npy`, `hadith_ids.npy` |
| 6 | `pooling.py` | All of the above | `qrels_ungraded.json` |

`build_all.py` writes `build_manifest.json` at the end recording the LK source commit SHA, corpus size, and artifact checksums.

---

## 5. Corpus

**Source**: LK Hadith Corpus (6 canonical Sunni collections)  
**Canonical size**: ~33,064 rows (exact count pending current pipeline rerun)  
**Schema**: See `hadiths.db` — key columns:

| Column | Description |
|--------|-------------|
| `id` | Auto-increment primary key |
| `Book` | One of: Bukhari, Muslim, AbuDaud, Nesai, IbnMaja, Tirmizi |
| `Hadith_Number` | LK-native hadith number within book |
| `Chapter_Number`, `Chapter_Title_English`, `Chapter_Title_Arabic` | Chapter metadata |
| `English_Text`, `Arabic_Text` | Full hadith text (isnad + matn) |
| `English_Isnad`, `Arabic_Isnad` | Narrator chain |
| `English_Matn`, `Arabic_Matn` | Hadith body text |
| `English_Grade`, `Arabic_Grade` | Raw grade strings from LK |
| `Grade` | Normalized grade: Sahih / Hasan / Da'if / Mawdu / Unknown |
| `English_Matn_Source`, `Arabic_Matn_Source` | `lk_original` or `reconstructed` |
| `Has_English_Matn`, `Has_Arabic_Matn` | Boolean content flags |
| `Preprocessed_English`, `Preprocessed_Arabic` | Full text, preprocessed |
| `Preprocessed_English_Isnad`, `Preprocessed_Arabic_Isnad` | Isnad, preprocessed |
| `Preprocessed_English_Matn`, `Preprocessed_Arabic_Matn` | Matn, preprocessed — **primary retrieval field** |

**All corpus construction and filtering decisions are documented in `docs/CORPUS_DECISIONS.md`.**

---

## 6. Preprocessing

**File**: `backend/scripts/preprocess.py`

Two independent pipelines — one for English, one for Arabic.

**English pipeline**:
1. Lowercase + remove all non-alpha characters (regex)
2. NLTK `word_tokenize`
3. WordNet lemmatization with POS tagging
4. Remove NLTK stopwords + custom isnad stopwords

**Arabic pipeline**:
1. Strip non-Arabic Unicode characters (regex)
2. Normalize alef variants, hamza, teh marbuta, tatweel (CAMeL Tools)
3. `simple_word_tokenize`
4. CAMeL MLE morphological disambiguation (calima-msa-r13)
5. Extract lemma from best analysis; fall back to raw diacritics-stripped token if no analysis
6. Filter by POS (remove prep, conj, part, punc)
7. Remove custom Arabic isnad stopwords

Both pipelines are run over three text fields (full text, isnad, matn) independently, producing six preprocessed columns. Only the matn columns are used for retrieval; the others exist for future experiments.

---

## 7. Retrieval Systems

**File**: `backend/scripts/search.py`

11 retrieval systems are implemented. All operate over the same canonical corpus.

| System | Type | Description |
|--------|------|-------------|
| Term Overlap | Sparse | Exact term match, ranked by TF |
| TF-IDF | Sparse | Classic TF × IDF weighting |
| BM25 | Sparse | Okapi BM25 (tuned k1, b) |
| BM25 + TF-IDF Hybrid | Sparse | Weighted fusion of BM25 and TF-IDF scores |
| BM25 + PRF | Sparse | BM25 with pseudo-relevance feedback query expansion |
| BM25 + TF-IDF + PRF | Sparse | Hybrid with PRF |
| Cosine Similarity | Dense | E5 embeddings, cosine similarity |
| Semantic Rerank | Dense | Cosine results reranked by cross-encoder |
| Semantic RRF | Dense+Sparse | Reciprocal Rank Fusion of BM25 and cosine |
| Cross-Encoder Rerank | Dense | BM25 results reranked by Jina reranker API |
| Final Pipeline | Dense | BM25 → Cosine rerank → Jina rerank |

**Dense retrieval details**:
- Model: `intfloat/multilingual-e5-large`
- Query prefix: `query: {text}`
- Passage prefix: `passage: {Matn}`; Arabic passages use query-side light normalization and diacritic removal. Building, training, and fine-tuned re-encoding share this representation. Existing embedding files require regeneration before claiming matn-only provenance.
- Reranker: Jina AI `jina-reranker-v3` via API (`JINA_API_KEY2` env var)
- Rate limit: 30-second wait enforced between Jina API calls

**Sparse retrieval details**:
- Indexes: `english_inverted_index.pkl`, `arabic_inverted_index.pkl`, `document_lengths.pkl`
- Input field: `Preprocessed_English_Matn` / `Preprocessed_Arabic_Matn` only
- Language detection: query is routed to the appropriate index by script

---

## 8. Fine-Tuning

**Full details**: `docs/FINE_TUNING.md`

Three LoRA adapters are trained on top of `intfloat/multilingual-e5-large`. The goal is to adapt E5 to the hadith domain and determine empirically which training signal produces the best retrieval improvement.

**Quick reference**:

| Mode | Training data source | Key file |
|------|---------------------|----------|
| `triplet` | `training_qrels_graded.json` (LLM-graded) | `finetune.py` |
| `kv_pairs` | `kv_pairs_verified.json` (concept-entity) | `finetune.py` |
| `combined` | Both merged | `finetune.py` |

**Hyperparameters** (all overridable via env vars):

| Parameter | Default | Env var |
|-----------|---------|---------|
| LoRA rank | 16 | `LORA_R` |
| LoRA alpha | 32 | `LORA_ALPHA` |
| LoRA dropout | 0.1 | `LORA_DROPOUT` |
| Batch size | 16 | `FINETUNE_BATCH_SIZE` |
| Learning rate | 2e-5 | `FINETUNE_LR` |
| Max epochs | 20 | `FINETUNE_EPOCHS` |
| Early stopping patience | 3 | `FINETUNE_PATIENCE` |
| Val split | 15% | `FINETUNE_VAL_SPLIT` |
| MNRL temperature | 0.05 | `MNRL_TEMPERATURE` |

**Loss**: Multiple Negative Ranking Loss (MNRL) with in-batch negatives.  
**Train/val split**: 85/15, fixed seed (42).  
**Output**: `backend/data/finetuned/{mode}/` containing the adapter weights and `training_history.json`.

---

## 9. Evaluation

**Full details**: `docs/EVALUATION.md`

**Evaluation queries**: 20 queries in `backend/data/queries.json` — 10 English, 10 Arabic.

**Metrics** (all at k=20):
- Precision@k, Recall@k
- nDCG@k
- Average Precision (AP) → MAP
- Mean Reciprocal Rank (MRR)
- F1@k

**Relevance judgments**: Human-annotated via the annotation platform. Each query is assigned to 3 annotators. Inter-annotator agreement is computed with Cohen's Kappa.

**Statistical significance**: Paired t-test, Wilcoxon signed-rank test, and bootstrap confidence intervals (1000 iterations) via `stats_tests.py`.

**Outputs**:
- `qrels_results.json` — per-query, per-system metric scores
- `stats_results.json` — significance test results
- `results_table.tex` — LaTeX table for paper
- `comparison_table.tex` — baseline vs fine-tuned comparison
- `delta_table.tex` — relative improvement percentages

---

## 10. Annotation Platform

**Files**: `backend/routers/annotation.py`, `backend/routers/auth.py`, `backend/core/`, `backend/manage.py`

The annotation platform is a web UI where human annotators rate hadith relevance for each query.

**Access**: Deployed with `APP_MODE=annotation`. This disables heavy model imports (E5, BM25 loaders) so the app runs on ~200MB RAM.

**Storage**: accounts, sessions, assignments, labels and KV pairs live in the application database
`backend/data/app.db`, created and upgraded by append-only migrations in `backend/core/migrations/`
(applied at startup and by `python manage.py migrate`). The corpus `hadiths.db` is opened read-only.
The first migration copies any annotation/KV data that older versions kept inside `hadiths.db`.

**Accounts**: there is no open signup (set `ALLOW_SIGNUP=1` to re-enable it). An admin creates accounts:
`python manage.py create-user <name> [--role admin]`; also `reset-password`, `set-role`, `deactivate`,
`list-users` and `backup --to <path>`. Each account gets a pseudonym (`A001`, ...) for exports.
Sessions expire after `SESSION_TTL_HOURS` of inactivity (default 72) and only token digests are stored.

**Blinding**: annotators see the query, its rubric, the narration text and the book name only.
Items are addressed by an opaque assignment id; hadith ids, strata, weights, LLM grades and other
annotators' labels never reach them, and the hadith lookup endpoints are admin-only in annotation mode.

**Flow** (validation rounds, `backend/routers/annotate.py` and `admin_rounds.py`):
1. The admin ingests a validation sample (`docs/INGESTION.md`), which creates a draft round with
   per-item weights, strata and overlap/pilot flags (admin-only).
2. The admin assigns the items (`research/assignment.py`: overlap items to k annotators, the rest
   dealt evenly across strata, each queue grouped by query), writes the round guidelines and opens it.
3. Annotators read and confirm the guidelines (re-confirmation is required when they change), then
   grade items 0/1/2 against the query rubric, or mark them unresolved or skipped. Grades 1 and 2
   need the supporting words selected from the narration. Active time per item is recorded.
4. The admin follows progress, reads agreement (`research/agreement.py`: quadratic-weighted kappa,
   ordinal Krippendorff's alpha, design-weighted LLM-vs-human comparison, per stratum and annotator)
   and exports labels with pseudonyms, optionally unblinded with weights, strata and LLM grades.

The previous whole-query annotation workflow (`/annotation/*`) was removed; its tables are kept in
`app.db` as history.

**Pooling** (`pooling.py`): Candidates are the union of top-50 results from six selected systems: BM25, BM25_ROCCHIO, COSINE_SIMILARITY, BM25_SEMANTIC_RERANK, BM25_RRF, and FINAL_PIPELINE. Outputs: `qrels_ungraded.json` and `pooling_manifest.json`, including contribution counts and failures. A failed contributor blocks pool export unless partial pooling is explicitly enabled.

**Important**: If the corpus changes (new `hadiths.db`), existing annotation assignments reference stale hadith IDs. Annotation must be restarted from scratch after any corpus rebuild.

---

## 11. LLM Grading Pipeline

**Files**: `backend/scripts/llm_grader.py`, `backend/scripts/llm_validation.py`

**Purpose**: Generate relevance judgments for the 100 training queries automatically, without requiring human annotation for training data.

**Two modes**:
- `--validate`: Grades the 20 human eval queries with the LLM, then compares to human judgments to measure agreement. This validates that LLM grades are reliable enough to use for training.
- Default: Grades all 100 training queries. Output: `training_qrels_graded.json`.

**Agreement threshold**: The paper requires Cohen's Kappa ≥ 0.40 (moderate agreement) to justify using LLM grades as training signal.

**Configuration** (env vars): `LLM_API_BASE`, `LLM_API_KEY`, `LLM_MODEL` — compatible with any OpenAI-compatible endpoint (GPT-4o, Ollama, etc.).

---

## 12. KV Pair Generation

**Files**: `backend/scripts/kv_generator.py`, `backend/routers/kv_pairs.py`

**Purpose**: Generate (concept, hadith) training pairs that teach E5 Islamic domain vocabulary it likely did not learn during general pretraining.

**Rationale**: A query like "the ruling on music and singing" uses domain-specific Islamic fiqh framing. General E5 may not associate this framing with the relevant hadiths. KV pairs are generated by extracting key Islamic concepts from hadith text using an LLM, then linking those concepts to the source hadiths. Fine-tuning on these pairs aligns the embedding space to Islamic terminology.

**Generation flow**:
1. LLM extracts concept-entity pairs from hadith matn text
2. Generated pairs are stored in `app.db` (the application database)
3. Human verifier uses the web UI (`/dev/kv-pairs`) to mark pairs as verified or rejected
4. Verified pairs are exported to `kv_pairs_verified.json`

**Scale**: Target ~1000 verified pairs across 10 Islamic topics.

---

## 13. Backend API

**File**: `backend/main.py`

**APP_MODE** (env var): Controls which routers and model loaders are initialized at startup.

| Mode | Loaded | Use case |
|------|--------|----------|
| `annotation` | Auth, annotation routers only | Annotation deployment — no heavy model imports |
| `search` (default) | All routers, E5 lazy-loaded | Development and production search |
| Any other / unset | All routers | Full system |

**Key env vars**:

| Variable | Purpose |
|----------|---------|
| `JINA_API_KEY2` | Jina reranker API key |
| `LK_HADITH_CORPUS_PATH` | Override path to LK clone |
| `APP_MODE` | Control which app features load |
| `FINETUNED_ADAPTER_PATH` | Path to a LoRA adapter to load for search |
| `LLM_API_BASE`, `LLM_API_KEY`, `LLM_MODEL` | LLM grader configuration |
| `VITE_API_BASE_URL` | Frontend API base URL (build-time) |

**Routers**:
- `GET/POST /search` — all 11 retrieval systems
- `/annotate/*` — annotator API for validation rounds (signed in, blinded)
- `/admin/*` — accounts, ingestion, catalogue, validation rounds, agreement and export (admin only)
- `GET /admin/benchmark` — nDCG/recall/precision/RR per ingested run against a judgment set, with
  bootstrap CIs, judged coverage and a tag filter; `/admin/benchmark/compare` (paired per-query
  comparison) and `/admin/benchmark/human-vs-llm` (ranking stability when human grades replace LLM
  grades). Metrics live in `backend/research/metrics.py` (gain 2^g − 1, standard log2(rank + 1)
  discount, pool-relative ideal ranking). The old file-based `/benchmark/*` endpoints were removed.
- `POST /auth/*` — sign in, sign out, current account (signup only with `ALLOW_SIGNUP=1`)
- `GET/POST /kv-pairs/*` — KV pair verification (signed in to read, admin to verify)
- `GET /hadith/{id}`, `GET /hadith/random` — single hadith (admin-only in annotation mode)
- `GET /healthz` — liveness plus applied schema version

---

## 14. Frontend

**Directory**: `frontend/src/`

React + TypeScript + Tailwind CSS + Vite SPA.

**Key pages**:
- Search page — bilingual hadith search
- Annotation page — relevance judgment UI for annotators
- Annotation guidelines page — instructions for annotators
- KV verification page — concept-entity pair verification UI
- Sign in / Sign up pages

**i18n**: Full English/Arabic UI translations in `frontend/src/i18n/translations/`.

**API base URL**: Set via `VITE_API_BASE_URL` at build time. Defaults to same-origin (empty); `npm run dev` proxies API calls to `http://localhost:8000` (see `docs/DEVELOPMENT.md`).

---

## 15. Deployment

**See**: `docs/DEPLOYMENT.md` for full Dokploy deployment instructions.

**Summary**:
- Docker-based deployment
- Port 8000 (backend serves both API and built frontend static files)
- Data volume must be mounted at `/app/backend/data` in the container
- For annotation-only deployment: `APP_MODE=annotation` — minimal RAM (~200MB)
- For full search deployment: E5 model loads lazily on first query (~3GB RAM after load)

---

## 16. Open Questions and Known Issues

| Issue | Status | Notes |
|-------|--------|-------|
| Second-stage drop not yet implemented | Pending | ~427 rows with empty preprocessed matn need to be dropped; pipeline currently fails with `ValueError` at preprocess step |
| Annotation must be restarted | Blocked | Depends on corpus rebuild completing |
| Only 4/20 queries have human judgments | Active bottleneck | Annotation is the critical path for the paper |
| `training_qrels_graded.json` not yet generated | Pending | Needs LLM endpoint |
| `kv_pairs_verified.json` not yet generated | Pending | Needs LLM generation + manual verification |
| LoRA adapters not yet trained | Pending | Needs GPU |
| Embeddings not yet generated | Pending | Needs GPU; blocked on preprocessing passing |
| Pooling not yet run | Pending | Blocked on embeddings |
| `build_manifest.json` references old corpus size | Stale | Will be corrected after pipeline rerun |

---

## 17. Key Invariants — Never Break These

These are design constraints that must be maintained for the system to function correctly. Any change that would violate these requires explicit discussion.

1. **English and Arabic indices must cover exactly the same set of hadith IDs.** `hadith_ids.npy` is shared between English and Arabic embeddings. If any row is indexable in one language but not the other, the alignment breaks.

2. **Retrieval fields are matn-only for both sparse and dense systems.** Isnad tokens must not appear in `Preprocessed_English_Matn` or `Preprocessed_Arabic_Matn`. Custom stopwords handle this.

3. **`hadith_ids.npy` must be aligned with both `english_embeddings.npy` and `arabic_embeddings.npy`.** All three arrays must have identical length. This is asserted at the end of `build_embeddings.py`.

4. **The corpus must be rebuilt deterministically.** No random sampling during corpus construction. Reconstruction rules are rule-based only. The LK source commit SHA is recorded for reproducibility.

5. **`APP_MODE=annotation` must not import E5 or BM25 loaders.** The annotation deployment environment does not have enough RAM. Routers that depend on search/benchmark functionality are conditionally loaded in `main.py`.

6. **Jina reranker calls must respect the 30-second rate limit.** `wait_for_jina_rate_limit()` in `search.py` enforces this. Do not remove it.

7. **Evaluation must use human-annotated qrels, not LLM-graded ones.** LLM grades are used only for the training data (`training_qrels_graded.json`). The 20 eval queries use `qrels_graded.json` from human annotators. These must not be mixed.
