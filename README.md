# Hadith Search

Hadith Search is a bilingual Arabic–English search site and an information retrieval research project. It uses six collections from the [LK Hadith Corpus](https://github.com/ShathaTm/LK-Hadith-Corpus) to study how different ranking methods retrieve relevant narrations and how closely LLM relevance judgments agree with human annotations.

## The site

- **Search** (`/user/search`): Search in Arabic or English, filter by collection or hadith grade, and read the narration in both languages.
- **Ranker comparison** (`/dev/compare`): Run the same query through two retrieval methods and inspect their rankings side by side.
- **Annotation and evaluation** (`/dev/annotate`, `/dev/admin/benchmark`): Annotators grade assigned query–hadith pairs. Admins import experiment inputs, manage annotation rounds, and evaluate retrieval runs against selected judgment sets.

The frontend uses React, TypeScript, and Vite. The FastAPI backend serves the search and research APIs. SQLite keeps the read-only corpus (`hadiths.db`) separate from the application database (`app.db`), which stores accounts, experiment inputs, and annotations.

## The experiments

**Retrieval.** The project compares lexical baselines such as BM25 and TF-IDF with dense retrieval, reciprocal rank fusion, and reranking. The code includes multilingual E5 and Arabic QulBERT retrieval, as well as a Jina cross-encoder reranker. The [corpus decisions](docs/CORPUS_DECISIONS.md) and [script guide](backend/scripts/README.md) document how the corpus and indexes are built, including the separate full-narration build.

**Judgment validation.** Ranked candidates are pooled for relevance assessment. Annotators label query–hadith pairs on a 0–2 relevance scale with query-specific criteria. Overlapping assignments allow annotator agreement to be measured, and the admin dashboard compares human and LLM grades on the same pairs.

**Evaluation.** The benchmark dashboard reports graded nDCG, precision, recall, reciprocal rank, and the fraction of top results that were judged. It also shows paired per-query differences and bootstrap confidence intervals. The public repository contains the [evaluation implementation](backend/research/) and [synthetic test fixtures](backend/tests/). Benchmark queries, rubrics, judge prompts, and measured results are kept private.

## Run locally

To start the annotation and admin app without downloading search models, install Python 3.12 and Node.js 22, then run these commands from the repository root in an activated virtual environment:

```bash
python -m pip install -r requirements-base.txt
cd backend
python manage.py migrate
python manage.py create-user reviewer --role admin
```

From `backend`, start the API with `APP_MODE=annotation`:

```bash
# Bash
APP_MODE=annotation python -m uvicorn main:app --reload --port 8000
```

```powershell
# PowerShell
$env:APP_MODE = 'annotation'
python -m uvicorn main:app --reload --port 8000
```

In a second terminal, from the repository root:

```bash
cd frontend
npm ci
npm run dev
```

Open [localhost:5173](http://localhost:5173). A clean database lets you sign in and explore the admin interface. Populating annotation rounds and benchmark views requires corpus and experiment inputs; see the [ingestion guide](docs/INGESTION.md).

To run search, install `requirements.txt` and provision the corpus, indexes, and embeddings described in the [script guide](backend/scripts/README.md) and [deployment guide](docs/DEPLOYMENT.md#5-search-deployment). Use `APP_MODE=search` for search or `APP_MODE=research` to preload the retrieval models. Set `JINA_API_KEY` to use the Jina reranker.

See [development](docs/DEVELOPMENT.md) for tests and [architecture](docs/ARCHITECTURE.md) for the application layout.
