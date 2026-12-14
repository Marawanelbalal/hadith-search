# Hadith Search

Hadith Search is a bilingual Arabic–English search site and an information retrieval research project. It uses six collections from the [LK Hadith Corpus](https://github.com/ShathaTm/LK-Hadith-Corpus) to study two questions: how lexical, dense, and combined rankings retrieve relevant narrations, and whether system rankings change when human grades replace LLM grades on a validation sample.

## The site

- **Search** (`/user/search`): Search in Arabic or English, filter by collection or hadith grade, and read the narration in both languages.
- **Ranker comparison** (`/dev/compare`): Run the same query through two retrieval methods and inspect their rankings side by side.
- **Annotation and evaluation** (`/dev/annotate`, `/dev/admin/benchmark`): Annotators grade assigned query–hadith pairs. Admins import experiment inputs, manage annotation rounds, and evaluate retrieval runs against selected judgment sets.

### Retrieval architecture

| Search path | How it ranks narrations |
| --- | --- |
| Default search (`bm25-prf`) | BM25 with pseudo-relevance feedback: retrieve an initial set, expand the query using terms from top results, and rank again. |
| Advanced Search (`final-pipeline`) | Retrieve up to 1,000 candidates each with BM25 and dense similarity. Merge them with reciprocal rank fusion (RRF, `k=60`), then rerank up to 100 fused candidates with `jina-reranker-v3` using full narration text. The API returns at most 50 results after filtering. |
| Comparison tools | Inspect BM25 (`bm25`), dense cosine retrieval (`cosine-similarity`), BM25 + dense fusion (`semantic-rrf`), and direct BM25 → Jina reranking (`cross-encoder-rerank`). |

Arabic and English each have a sparse index. The dense query path selects `intfloat/multilingual-e5-large` for English and `FDSRashid/QulBERT` for Arabic. Embedding rows are mapped to SQLite records by hadith ID. If the English ID array does not match the ID order used by the loader, English dense requests return `503`; sparse retrieval still works. Search responses include the Arabic and English texts, collection and chapter metadata, and the hadith grade. See the [API routes](backend/routers/search.py) and [ranking implementation](backend/scripts/retrieval/search.py).

## The experiments

1. **Prepare the corpus.** The bilingual matn build reconstructs missing fields when it can infer them from the source text and retains rows with matn (narration body) in both languages. A separate full-narration build includes records with Arabic full text even if a matn field or an English translation is missing. It records source IDs and exclusions so a snapshot can be traced back to the original CSVs.
2. **Pool and judge candidates.** Offline rankings supply a pool of query–hadith pairs. The admin interface and CLI can import queries, rubrics, pools, ranked runs, judgment sets, and validation samples. Imports support a dry run and record file provenance. See the [ingestion formats and validation rules](docs/INGESTION.md).
3. **Run human validation.** Annotators grade assigned pairs on a 0–2 relevance scale using query-specific criteria. Judges see a snapshot of the narration text. Overlapping assignments support inter-annotator agreement analysis. Admins can inspect agreement between human and LLM grades on the same pairs.
4. **Compare runs.** The benchmark computes graded nDCG, precision, recall, reciprocal rank, and judged coverage. nDCG uses graded gains (`2^grade − 1`) and an ideal ranking based on the judged pool. Unjudged hits count as non-relevant; coverage shows how many retrieved hits actually have a judgment. The dashboard reports per-query scores and paired differences with bootstrap intervals. To check whether system ordering changes, it can replace the LLM grades for human-graded items and rescore the same runs, keeping the other LLM grades in place.

### Experiment notes and findings

**Corpus reconstruction.** The bilingual matn build can assemble a missing full-text field from the available body and chain of transmission. It can recover a missing matn by removing a matching chain from the start of the full text, or recover the chain by removing a matching matn from the end. The documented validation run recovered **450 Arabic matn fields**. After reconstruction, **597 records** still lacked a matn in one or both languages, leaving **33,491 records** after the first filter. These counts describe the bilingual matn build; the separate full-narration build uses Arabic full text as its eligibility criterion. The [corpus notes](docs/CORPUS_DECISIONS.md) record the audit and filtering decisions.

The corpus audit also flagged **410 Arabic punctuation-only matn fields** and **17 English cross-reference fields** that became empty during preprocessing. These were candidates for a second filter; the audit does not establish a final post-filter corpus size.

**Lemmatization.** On the 34,084-record full-narration snapshot, the exported preprocessing reports show that Arabic full-text vocabulary fell from **60,952 to 15,522** distinct tokens (74.5%), while the token count stayed at 2,261,870. English vocabulary fell from **43,081 to 39,005** (9.5%). A six-query development check inspected the top three BM25 results without blinding and found mixed changes. Vocabulary compression alone does not establish a retrieval gain. The [build commands below](#build-a-separate-full-narration-snapshot) reproduce the two index variants.

**Retrieval and judge validation.** The [ranking comparison](backend/research/benchmark.py) evaluates runs on shared queries and shows where one ranker gains or loses against another. To assess the LLM judge, the [agreement code](backend/research/agreement.py) reports exact and binary agreement, a grade confusion matrix, and quadratic-weighted Cohen’s kappa. Overlapping human assignments also support ordinal Krippendorff’s alpha. The benchmark separately uses Kendall’s tau to measure how much the *ordering of retrieval systems* changes when human grades replace LLM grades on the validation sample. Item-level agreement and system-order agreement answer different questions.

**E5 domain adaptation.** The [fine-tuning design](docs/FINE_TUNING.md) compares unchanged multilingual E5 with three LoRA setups: train on relevant query–matn pairs, train on verified concept–matn pairs to test domain vocabulary, or combine both. Training uses multiple-negatives ranking loss, with other passages in the batch serving as negatives. The public design notes describe the comparison to run; they do not report an adapter winning over the base model.

### Arabic benchmark results

This offline experiment is separate from the website's default and Advanced Search pipelines. It compares nine retrievers on **50 Arabic information needs** and **34,084 full narrations**. BM25 uses lemmatized full text. Dense models encode the same 34,491 overlapping chunks, which fit within 512 tokens for all participating tokenizers. A narration's score is its highest chunk cosine similarity.

**Judge and pool selection.** GPT‑6.1 Sol and GPT‑6 Luna agreed on **90.7%** of 1,000 shared query–hadith pairs (κ = **0.743**). An unblinded review informed the choice of Sol; this is inter-model agreement. In a separate four-query depth probe, extending the pool from 50 to 100 per system added **44, 26, 1, and 5** relevant narrations on Q16, Q38, Q25, and Q43, respectively. The probe motivated the deeper pool; the four queries were chosen to include both high- and low-yield cases.

**Depth 50: all 50 queries fully judged.** The pooled union contains **14,099 pairs**, graded by GPT‑6.1 Sol. Results are means across the 50 queries:

| System | nDCG@10 | MRR@10 | Precision@10 | Pooled recall@50 |
| --- | ---: | ---: | ---: | ---: |
| Qwen3 8B | 0.7061 | 0.8992 | 0.7580 | 0.4863 |
| Badr | 0.5006 | 0.7258 | 0.5680 | 0.3235 |
| Muffakir | 0.4966 | 0.8361 | 0.5740 | 0.3217 |
| GATE-AraBERT | 0.4534 | 0.7617 | 0.5140 | 0.2982 |
| BGE-M3 | 0.3439 | 0.6029 | 0.4240 | 0.2133 |
| E5 | 0.3245 | 0.5593 | 0.4040 | 0.2289 |
| BM25 | 0.3151 | 0.5887 | 0.3800 | 0.2072 |
| Qwen3 0.6B | 0.3082 | 0.5643 | 0.3600 | 0.2002 |
| QulBERT | 0.2765 | 0.5557 | 0.3520 | 0.2098 |

Qwen3 8B led nDCG@10 by **0.2055** over Badr (paired bootstrap 95% CI **0.1376–0.2786**; 36 wins, 8 ties, 6 losses). Binary metrics count grades 1 and 2 as relevant. Recall is measured against judged relevant documents in the pool, so it does not estimate recall over the entire corpus.

**Depth 100: partial snapshot.** **20,384 of 27,509 pairs** have grades, and **23 of 50 queries** have complete pools. On those 23 queries, nDCG@10 was **0.6276** for Qwen3 8B, **0.4664** for Badr, and **0.2877** for BM25. This scores a different query subset against a deeper pool; it cannot measure the effect of depth by comparison with the 50-query averages above. Both tables use model-generated relevance grades and should be read as results for this benchmark snapshot.

The [public benchmark files](docs/research/arabic-benchmark/) contain the query text, ranked IDs, grades, aggregate and per-query scores, and supporting experiment outputs.

## Run locally

Use Python 3.12 and Node.js 22, the versions used by CI. From the repository root, create a Python virtual environment:

```bash
python -m venv venv
```

Activate it with `source venv/bin/activate` on Bash or `.\venv\Scripts\Activate.ps1` on PowerShell. Install the base dependencies for the annotation and admin app:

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

Open [localhost:5173](http://localhost:5173). Vite proxies API requests to port 8000. A clean database lets you sign in and explore `/dev/admin`. To populate annotation rounds or benchmark tables, load a corpus and the [required research inputs](docs/INGESTION.md). The API health check is at [localhost:8000/healthz](http://localhost:8000/healthz).

### Enable search

From the repository root, install the search dependencies and language data in the same environment:

```bash
python -m pip install -r requirements.txt
python -m nltk.downloader punkt_tab stopwords wordnet averaged_perceptron_tagger_eng
camel_data -i disambig-mle-calima-msa-r13
```

Put the corpus DB and compatible retrieval artifacts in `backend/data/`:

| Files | Used for |
| --- | --- |
| `hadiths.db` | Narration text, references, grades, and document IDs |
| `english_inverted_index.pkl`, `arabic_inverted_index.pkl`, `document_lengths.pkl` | Sparse retrieval |
| `english_embeddings.npy`, `hadith_ids.npy` | English dense retrieval |
| `embeddings/qulbert/arabic_embeddings.npy`, `embeddings/qulbert/hadith_ids.npy`, `embeddings/qulbert/metadata.json` | Arabic dense retrieval and model revision |

Start the backend from `backend` as above with `APP_MODE=search`. Use `APP_MODE=research` to also preload E5 and QulBERT at startup. Set `JINA_API_KEY` in the environment or a local `.env` file to use the Jina reranker. Plain BM25 and BM25 with feedback run without that key. See [search deployment](docs/DEPLOYMENT.md#5-search-deployment) for the runtime layout.

## Build the corpus and indexes

Run the following from `backend` with the search dependencies installed. If the LK corpus is missing, the importer uses Git to clone it into `data/raw/LK-Hadith-Corpus`. To use a pinned checkout elsewhere, set `LK_HADITH_CORPUS_PATH` to its path before running the build.

```bash
python -m scripts.build_all --skip-embeddings
```

The orchestrator builds the bilingual matn corpus, profiles it, preprocesses the available text fields, and builds sparse indexes over the preprocessed **full narration** columns. It prompts before overwriting existing outputs and writes `data/build_manifest.json`. Use `--force` to rebuild without prompts. The manifest contains some legacy field descriptions; use the script implementations for the fields actually indexed. `--skip-embeddings` also skips pooling, which requires private benchmark tooling.

| Step | Command | Output |
| --- | --- | --- |
| Import | `python -m scripts.corpus.data_creation` | `data/hadiths.db` and dropped-row audit |
| Profile | `python -m scripts.corpus.profile` | Read-only corpus report |
| Preprocess | `python -m scripts.corpus.preprocess` | English and Arabic preprocessed columns for full narration, matn, and isnad (chain of transmission), where available |
| Index | `python -m scripts.retrieval.build_inverted_index` | Bilingual full-text inverted indexes and document lengths |
| Legacy E5 embeddings | `python -m scripts.retrieval.build_embeddings` | English and Arabic matn embeddings and their ID array. CUDA is recommended; the script prompts before falling back to CPU. |

The legacy E5 builder does not create the QulBERT artifacts required for Arabic dense search. Provision those separately. Use indexes and embeddings from the same corpus snapshot. The English and QulBERT `hadith_ids.npy` files must match in both values and order.

### Build a separate full-narration snapshot

From `backend`, use a new output directory. The builder refuses to overwrite an existing one:

```bash
python -m scripts.corpus.build_full_text_corpus --source data/raw/LK-Hadith-Corpus --output data/full-text-v1
python -m scripts.corpus.preprocess --database data/full-text-v1/hadiths.db
python -m scripts.retrieval.build_inverted_index --database data/full-text-v1/hadiths.db
```

Pass `--no-lemmatization` to both preprocessing and indexing to compare rankings with and without lemmatization on the same documents. This writes separate `_normalized.pkl` index files. The snapshot writes a manifest, an ID mapping, and excluded records. See the [script guide](backend/scripts/README.md) and [corpus decisions](docs/CORPUS_DECISIONS.md) for the build variants and earlier matn-focused work. The original corpus is described in [Altammami, Atwell, and Alsalka (LREC 2020)](https://aclanthology.org/2020.lrec-1.415/).

## Repository layout

```text
backend/
  core/                 Settings, auth, database access, and migrations
  routers/              FastAPI routes for search, annotation, and admin
  research/             Ingestion, assignments, agreement, and evaluation
  scripts/corpus/       Corpus import, profiling, and preprocessing
  scripts/retrieval/    Sparse indexes, embeddings, and ranking
  scripts/training/     Fine-tuning and training-data utilities
  scripts/checks/       Corpus and retrieval diagnostics
  tests/                Backend tests with synthetic fixtures
  data/                 Local corpus, indexes, and app database (git-ignored)
frontend/src/
  pages/                Search, comparison, annotation, and admin pages
  components/           Shared React UI
  api/                  Request client and authentication
  i18n/                 Arabic and English translations
docs/                   Architecture, development, ingestion, and deployment
```

The frontend uses React, TypeScript, Tailwind CSS, and Vite. FastAPI serves the APIs and the production frontend. SQLite separates the read-only search corpus (`hadiths.db`) from accounts, research inputs, and annotations (`app.db`). Retrieval uses NLTK and CAMeL Tools for language processing and Sentence Transformers for dense embeddings.

## Development checks

- **Backend:** Install `requirements-dev.txt` from the repository root, then run `python -m pytest` from `backend`.
- **Frontend:** Run `npm run check` from `frontend` for lint, tests, type-checking, and the production build.

See [development](docs/DEVELOPMENT.md) for contributor instructions and [deployment](docs/DEPLOYMENT.md) for Docker, Dokploy, and database backups.
