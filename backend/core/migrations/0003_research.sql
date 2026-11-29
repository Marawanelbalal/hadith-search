-- Research data: queries, rubrics, pools, judgments, system runs, validation rounds and labels.
-- Every ingested file is recorded in ingest_batches (provenance: who, when, which file hash).

CREATE TABLE ingest_batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    filename TEXT,
    sha256 TEXT NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('merge', 'replace')),
    uploaded_by INTEGER REFERENCES annotators(id) ON DELETE SET NULL,
    uploaded_at TEXT NOT NULL,
    row_count INTEGER NOT NULL,
    report_json TEXT NOT NULL,
    UNIQUE (kind, name, sha256)
);

CREATE TABLE queries (
    query_id TEXT PRIMARY KEY,
    text_ar TEXT NOT NULL,
    text_en TEXT,
    split TEXT NOT NULL DEFAULT 'test' CHECK (split IN ('test', 'dev', 'train')),
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'held_out', 'retired')),
    batch_id INTEGER REFERENCES ingest_batches(id),
    updated_at TEXT NOT NULL
);

CREATE TABLE query_tags (
    query_id TEXT NOT NULL REFERENCES queries(query_id) ON DELETE CASCADE,
    facet TEXT NOT NULL,
    value TEXT NOT NULL,
    PRIMARY KEY (query_id, facet, value)
);

CREATE TABLE rubrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    query_id TEXT NOT NULL REFERENCES queries(query_id) ON DELETE CASCADE,
    version INTEGER NOT NULL,
    grade0 TEXT NOT NULL,
    grade1 TEXT NOT NULL,
    grade2 TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    is_current INTEGER NOT NULL DEFAULT 0,
    batch_id INTEGER REFERENCES ingest_batches(id),
    created_at TEXT NOT NULL,
    UNIQUE (query_id, version)
);
CREATE UNIQUE INDEX idx_rubrics_current ON rubrics(query_id) WHERE is_current = 1;

CREATE TABLE pools (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    manifest_json TEXT,
    batch_id INTEGER REFERENCES ingest_batches(id),
    created_at TEXT NOT NULL
);

CREATE TABLE pool_items (
    pool_id INTEGER NOT NULL REFERENCES pools(id) ON DELETE CASCADE,
    query_id TEXT NOT NULL,
    hadith_id INTEGER NOT NULL,
    text_snapshot TEXT NOT NULL,
    sources_json TEXT,
    PRIMARY KEY (pool_id, query_id, hadith_id)
);

CREATE TABLE judgment_sets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    kind TEXT NOT NULL DEFAULT 'llm' CHECK (kind IN ('llm', 'human_adjudicated')),
    model TEXT,
    batch_id INTEGER REFERENCES ingest_batches(id),
    created_at TEXT NOT NULL
);

CREATE TABLE judgments (
    set_id INTEGER NOT NULL REFERENCES judgment_sets(id) ON DELETE CASCADE,
    query_id TEXT NOT NULL,
    hadith_id INTEGER NOT NULL,
    grade INTEGER NOT NULL CHECK (grade IN (0, 1, 2)),
    justification TEXT,
    needs_second_opinion INTEGER NOT NULL DEFAULT 0,
    model TEXT,
    PRIMARY KEY (set_id, query_id, hadith_id)
);

CREATE TABLE runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    system TEXT NOT NULL,
    config_json TEXT,
    batch_id INTEGER REFERENCES ingest_batches(id),
    created_at TEXT NOT NULL
);

CREATE TABLE run_results (
    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    query_id TEXT NOT NULL,
    hadith_id INTEGER NOT NULL,
    rank INTEGER NOT NULL CHECK (rank >= 1),
    score REAL,
    PRIMARY KEY (run_id, query_id, hadith_id)
);
CREATE INDEX idx_run_results_rank ON run_results(run_id, query_id, rank);

CREATE TABLE validation_rounds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    kind TEXT NOT NULL DEFAULT 'main' CHECK (kind IN ('pilot', 'main')),
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'open', 'closed')),
    pool_id INTEGER REFERENCES pools(id),
    judgment_set_id INTEGER REFERENCES judgment_sets(id),
    guidelines_md TEXT NOT NULL DEFAULT '',
    guidelines_version INTEGER NOT NULL DEFAULT 1,
    design_json TEXT,
    batch_id INTEGER REFERENCES ingest_batches(id),
    created_at TEXT NOT NULL
);

-- Weight, stratum and overlap/pilot flags are admin-only; they are never sent to annotators.
CREATE TABLE round_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    round_id INTEGER NOT NULL REFERENCES validation_rounds(id) ON DELETE CASCADE,
    query_id TEXT NOT NULL REFERENCES queries(query_id),
    hadith_id INTEGER NOT NULL,
    rubric_id INTEGER REFERENCES rubrics(id),
    text_snapshot TEXT NOT NULL,
    book TEXT,
    weight REAL NOT NULL DEFAULT 1.0,
    stratum_json TEXT,
    frame_source TEXT,
    is_overlap INTEGER NOT NULL DEFAULT 0,
    is_pilot INTEGER NOT NULL DEFAULT 0,
    UNIQUE (round_id, query_id, hadith_id)
);

-- The assignment id is the opaque identifier annotators see instead of the hadith id.
CREATE TABLE item_assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    round_item_id INTEGER NOT NULL REFERENCES round_items(id) ON DELETE CASCADE,
    annotator_id INTEGER NOT NULL REFERENCES annotators(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    assigned_at TEXT NOT NULL,
    UNIQUE (round_item_id, annotator_id)
);
CREATE INDEX idx_item_assignments_annotator ON item_assignments(annotator_id, position);

CREATE TABLE labels (
    assignment_id INTEGER PRIMARY KEY REFERENCES item_assignments(id) ON DELETE CASCADE,
    status TEXT NOT NULL CHECK (status IN ('graded', 'unresolved', 'skipped')),
    grade INTEGER CHECK (grade IN (0, 1, 2)),
    evidence_text TEXT,
    evidence_start INTEGER,
    evidence_end INTEGER,
    notes TEXT,
    active_ms INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK (status != 'graded' OR grade IS NOT NULL),
    CHECK (status = 'graded' OR grade IS NULL),
    CHECK (grade IS NULL OR grade = 0 OR (evidence_text IS NOT NULL AND length(evidence_text) > 0))
);

CREATE TABLE label_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    assignment_id INTEGER NOT NULL REFERENCES item_assignments(id) ON DELETE CASCADE,
    payload_json TEXT NOT NULL,
    at TEXT NOT NULL
);

CREATE TABLE onboarding_acks (
    annotator_id INTEGER NOT NULL REFERENCES annotators(id) ON DELETE CASCADE,
    round_id INTEGER NOT NULL REFERENCES validation_rounds(id) ON DELETE CASCADE,
    guidelines_version INTEGER NOT NULL,
    at TEXT NOT NULL,
    PRIMARY KEY (annotator_id, round_id, guidelines_version)
);
