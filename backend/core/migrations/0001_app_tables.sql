CREATE TABLE annotators (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    password_salt TEXT NOT NULL,
    pw_iterations INTEGER NOT NULL,
    role TEXT NOT NULL DEFAULT 'annotator' CHECK (role IN ('admin', 'annotator')),
    is_active INTEGER NOT NULL DEFAULT 1,
    pseudonym TEXT UNIQUE,
    created_at TEXT NOT NULL,
    last_login_at TEXT
);

CREATE TABLE sessions (
    token_sha256 TEXT PRIMARY KEY,
    annotator_id INTEGER NOT NULL REFERENCES annotators(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE INDEX idx_sessions_annotator ON sessions(annotator_id);

CREATE TABLE assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    annotator_id INTEGER NOT NULL REFERENCES annotators(id) ON DELETE CASCADE,
    query_id TEXT NOT NULL,
    assigned_at TEXT NOT NULL,
    UNIQUE (annotator_id, query_id)
);

CREATE TABLE annotations (
    annotator_id INTEGER NOT NULL REFERENCES annotators(id) ON DELETE CASCADE,
    query_id TEXT NOT NULL,
    hadith_id INTEGER NOT NULL,
    label INTEGER NOT NULL CHECK (label IN (0, 1, 2)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (annotator_id, query_id, hadith_id)
);

CREATE TABLE annotation_progress (
    annotator_id INTEGER NOT NULL REFERENCES annotators(id) ON DELETE CASCADE,
    query_id TEXT NOT NULL,
    current_index INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (annotator_id, query_id)
);

CREATE TABLE kv_pairs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic TEXT NOT NULL,
    language TEXT NOT NULL,
    concept_en TEXT NOT NULL,
    concept_ar TEXT NOT NULL,
    entity_en TEXT NOT NULL,
    entity_ar TEXT NOT NULL,
    hadith_id INTEGER NOT NULL,
    hadith_en TEXT,
    hadith_ar TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    verified_at TEXT
);
CREATE INDEX idx_kv_pairs_status ON kv_pairs(status);
CREATE INDEX idx_kv_pairs_topic ON kv_pairs(topic);
