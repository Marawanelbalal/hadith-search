"""Central path registry for backend data artifacts.

All scripts and the running app should import paths from here instead of
recomputing DATA_DIR inline. This keeps the data layout in one place.

Layout migration note:
    The physical reorg of ``backend/data`` into semantic subdirectories
    (corpus, queries, indexes, embeddings, qrels, training, results,
    validation) is deferred. Every group directory below currently points
    at DATA_DIR (the flat layout on disk today). When the files are
    physically moved, flip the relevant ``*_DIR`` line to
    ``DATA_DIR / "<subdir>"`` and every dependent path follows.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Roots
# ---------------------------------------------------------------------------
CONFIG_DIR = Path(__file__).resolve().parent
BACKEND_DIR = CONFIG_DIR.parent
DATA_DIR = BACKEND_DIR / "data"

# ---------------------------------------------------------------------------
# Semantic group directories
#
# These currently all resolve to the flat DATA_DIR. To perform the physical
# reorg later, change a single line here (e.g. CORPUS_DIR = DATA_DIR / "corpus")
# and move the corresponding files on disk.
# ---------------------------------------------------------------------------
CORPUS_DIR = DATA_DIR
QUERIES_DIR = DATA_DIR
INDEXES_DIR = DATA_DIR
EMBEDDINGS_DIR = DATA_DIR
QRELS_DIR = DATA_DIR
TRAINING_DIR = DATA_DIR
RESULTS_DIR = DATA_DIR
VALIDATION_DIR = DATA_DIR

# ---------------------------------------------------------------------------
# Corpus
# ---------------------------------------------------------------------------
DB_PATH = CORPUS_DIR / "hadiths.db"
RAW_DATA_DIR = CORPUS_DIR / "raw"
DEFAULT_LK_PATH = RAW_DATA_DIR / "LK-Hadith-Corpus"
DROPPED_ROWS_PATH = CORPUS_DIR / "dropped_lk_rows.json"
BUILD_MANIFEST_PATH = CORPUS_DIR / "build_manifest.json"

# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------
QUERIES_PATH = QUERIES_DIR / "queries.json"

# ---------------------------------------------------------------------------
# Inverted indexes / document lengths
# ---------------------------------------------------------------------------
EN_II_PATH = INDEXES_DIR / "english_inverted_index.pkl"
AR_II_PATH = INDEXES_DIR / "arabic_inverted_index.pkl"
DOC_LEN_PATH = INDEXES_DIR / "document_lengths.pkl"

# ---------------------------------------------------------------------------
# Embeddings
# ---------------------------------------------------------------------------
EN_EMB_PATH = EMBEDDINGS_DIR / "english_embeddings.npy"
AR_EMB_PATH = EMBEDDINGS_DIR / "arabic_embeddings.npy"
HADITH_IDS_PATH = EMBEDDINGS_DIR / "hadith_ids.npy"

# ---------------------------------------------------------------------------
# Qrels (relevance judgments)
# ---------------------------------------------------------------------------
QRELS_GRADED_PATH = QRELS_DIR / "qrels_graded.json"
QRELS_UNGRADED_PATH = QRELS_DIR / "qrels_ungraded.json"
TRAINING_QRELS_GRADED_PATH = QRELS_DIR / "training_qrels_graded.json"
POOLING_MANIFEST_PATH = QRELS_DIR / "pooling_manifest.json"

# ---------------------------------------------------------------------------
# Training artifacts
# ---------------------------------------------------------------------------
TRAINING_QUERIES_PATH = TRAINING_DIR / "training_queries.json"
KV_PAIRS_VERIFIED_PATH = TRAINING_DIR / "kv_pairs_verified.json"
FINETUNED_DIR = TRAINING_DIR / "finetuned"

# ---------------------------------------------------------------------------
# Evaluation results
# ---------------------------------------------------------------------------
RESULTS_PATH = RESULTS_DIR / "qrels_results.json"
STATS_RESULTS_PATH = RESULTS_DIR / "stats_results.json"
RESULTS_TABLE_PATH = RESULTS_DIR / "results_table.tex"
COMPARISON_TABLE_PATH = RESULTS_DIR / "comparison_table.tex"
DELTA_TABLE_PATH = RESULTS_DIR / "delta_table.tex"
COMPARISON_RESULTS_PATH = RESULTS_DIR / "comparison_results.json"

# ---------------------------------------------------------------------------
# LLM validation
# ---------------------------------------------------------------------------
LLM_EVAL_GRADES_PATH = VALIDATION_DIR / "llm_eval_grades.json"
LLM_VALIDATION_TABLE_PATH = VALIDATION_DIR / "llm_validation_table.tex"
LLM_VALIDATION_REPORT_PATH = VALIDATION_DIR / "llm_validation_report.json"


def finetuned_results_path(mode: str) -> Path:
    return RESULTS_DIR / f"finetuned_results_{mode}.json"


def finetuned_stats_path(mode: str) -> Path:
    return RESULTS_DIR / f"finetuned_stats_{mode}.json"


def finetuned_results_table_path(mode: str) -> Path:
    return RESULTS_DIR / f"finetuned_results_table_{mode}.tex"
