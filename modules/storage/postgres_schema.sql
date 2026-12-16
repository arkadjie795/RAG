-- ==============================================================================
-- BPS RAG3321 Unified PostgreSQL & pgvector Schema
-- ==============================================================================

-- Enable vector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Publication Registry Table
CREATE TABLE IF NOT EXISTS publications (
    publication_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    release_date TEXT,
    category TEXT DEFAULT 'Umum',
    pdf_url TEXT,
    local_file_path TEXT,
    file_size_bytes BIGINT DEFAULT 0,
    checksum_sha256 TEXT,
    download_status TEXT DEFAULT 'PENDING',
    extraction_status TEXT DEFAULT 'PENDING',
    total_tables_extracted INTEGER DEFAULT 0,
    total_chunks_indexed INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_pub_status ON publications (download_status, extraction_status);
CREATE INDEX IF NOT EXISTS idx_pub_category ON publications (category);

-- 2. Statistical Tables Granular Storage Table
CREATE TABLE IF NOT EXISTS statistical_tables (
    table_id TEXT PRIMARY KEY,
    doc_id TEXT REFERENCES publications(publication_id) ON DELETE CASCADE,
    doc_title TEXT,
    table_number TEXT,
    table_title TEXT NOT NULL,
    halaman INTEGER DEFAULT 1,
    kecamatan TEXT DEFAULT 'Kabupaten Demak',
    tahun TEXT,
    satuan TEXT DEFAULT 'N/A',
    sumber TEXT DEFAULT 'BPS Kabupaten Demak',
    catatan TEXT,
    kolom JSONB DEFAULT '[]'::jsonb,
    records JSONB DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_st_doc_id ON statistical_tables (doc_id);
CREATE INDEX IF NOT EXISTS idx_st_kecamatan ON statistical_tables (kecamatan);
CREATE INDEX IF NOT EXISTS idx_st_tahun ON statistical_tables (tahun);

-- Non-destructive extension for Official BPS Web API Tables & Menu/Submenu/Subsubmenu Hierarchy
ALTER TABLE statistical_tables ADD COLUMN IF NOT EXISTS source_type TEXT DEFAULT 'pdf_extraction';
ALTER TABLE statistical_tables ADD COLUMN IF NOT EXISTS menu_name TEXT;
ALTER TABLE statistical_tables ADD COLUMN IF NOT EXISTS submenu_name TEXT;
ALTER TABLE statistical_tables ADD COLUMN IF NOT EXISTS subsubmenu_name TEXT;
ALTER TABLE statistical_tables ADD COLUMN IF NOT EXISTS api_hierarchy JSONB DEFAULT '{}'::jsonb;

CREATE INDEX IF NOT EXISTS idx_st_source_type ON statistical_tables (source_type);
CREATE INDEX IF NOT EXISTS idx_st_menu_name ON statistical_tables (menu_name);
CREATE INDEX IF NOT EXISTS idx_st_submenu_name ON statistical_tables (submenu_name);

-- 3. Vector Chunks Storage with pgvector & Full-Text Search
CREATE TABLE IF NOT EXISTS vector_chunks (
    chunk_id TEXT PRIMARY KEY,
    doc_id TEXT,
    table_id TEXT,
    tipe_konten TEXT DEFAULT 'tabel_baris',
    daerah TEXT DEFAULT 'Kabupaten Demak',
    kategori TEXT DEFAULT 'Umum',
    tahun TEXT,
    halaman INTEGER DEFAULT 1,
    judul_tabel TEXT,
    satuan TEXT DEFAULT 'N/A',
    sumber TEXT DEFAULT 'BPS Kabupaten Demak',
    representasi_teks TEXT NOT NULL,
    metadata JSONB DEFAULT '{}'::jsonb,
    embedding vector(384),
    tsv tsvector
);

-- HNSW Vector Index for Cosine Similarity Search
CREATE INDEX IF NOT EXISTS idx_chunks_embedding_hnsw 
ON vector_chunks USING hnsw (embedding vector_cosine_ops);

-- GIN Index for Indonesian Lexical Full-Text Search
CREATE INDEX IF NOT EXISTS idx_chunks_tsv 
ON vector_chunks USING gin (tsv);

-- B-Tree Filter Indexes
CREATE INDEX IF NOT EXISTS idx_chunks_daerah ON vector_chunks (daerah);
CREATE INDEX IF NOT EXISTS idx_chunks_tahun ON vector_chunks (tahun);
CREATE INDEX IF NOT EXISTS idx_chunks_kategori ON vector_chunks (kategori);
CREATE INDEX IF NOT EXISTS idx_chunks_tipe ON vector_chunks (tipe_konten);

-- 4. Persistent Embedding Cache Table
CREATE TABLE IF NOT EXISTS embedding_cache (
    text_hash TEXT PRIMARY KEY,
    model_name TEXT NOT NULL,
    embedding vector(384) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_emb_cache_model ON embedding_cache (model_name);

-- === AUDIT & CONSISTENCY MONITORING SCHEMA ===
-- 5. Data Consistency & Blind Spot Audit Tables (Non-Destructive)
CREATE TABLE IF NOT EXISTS data_audit_runs (
    run_id TEXT PRIMARY KEY,
    started_at TIMESTAMPTZ DEFAULT NOW(),
    finished_at TIMESTAMPTZ,
    status TEXT NOT NULL DEFAULT 'RUNNING',
    trigger_type TEXT DEFAULT 'manual',
    total_tables_scanned INTEGER DEFAULT 0,
    total_messages_scanned INTEGER DEFAULT 0,
    total_findings INTEGER DEFAULT 0,
    open_findings INTEGER DEFAULT 0,
    error_message TEXT
);

CREATE TABLE IF NOT EXISTS data_inconsistencies (
    finding_id TEXT PRIMARY KEY,
    run_id TEXT REFERENCES data_audit_runs(run_id) ON DELETE CASCADE,
    finding_fingerprint TEXT NOT NULL,
    finding_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    indicator_key TEXT,
    tahun TEXT,
    kecamatan TEXT,
    doc_id_a TEXT,
    doc_title_a TEXT,
    halaman_a INTEGER,
    table_id_a TEXT,
    table_number_a TEXT,
    table_title_a TEXT,
    doc_id_b TEXT,
    doc_title_b TEXT,
    halaman_b INTEGER,
    table_id_b TEXT,
    table_number_b TEXT,
    table_title_b TEXT,
    row_label TEXT,
    col_label TEXT,
    value_a TEXT,
    value_b TEXT,
    diff_display TEXT,
    sample_question TEXT,
    occurrence_count INTEGER DEFAULT 1,
    candidate_doc_ids JSONB DEFAULT '[]'::jsonb,
    details JSONB DEFAULT '{}'::jsonb,
    status TEXT DEFAULT 'OPEN',
    resolution_note TEXT DEFAULT '',
    resolved_by TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_inconsistencies_status_type ON data_inconsistencies (status, finding_type);
CREATE INDEX IF NOT EXISTS idx_inconsistencies_fingerprint ON data_inconsistencies (finding_fingerprint);
CREATE INDEX IF NOT EXISTS idx_inconsistencies_indicator_tahun ON data_inconsistencies (indicator_key, tahun);

CREATE TABLE IF NOT EXISTS data_authority_rules (
    rule_id TEXT PRIMARY KEY,
    indicator_key TEXT NOT NULL,
    tahun TEXT,
    kecamatan TEXT DEFAULT 'Kabupaten Demak',
    preferred_doc_id TEXT NOT NULL,
    preferred_doc_title TEXT,
    preferred_table_id TEXT,
    reason TEXT DEFAULT '',
    is_active BOOLEAN DEFAULT TRUE,
    created_by TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_authority_active_indicator ON data_authority_rules (is_active, indicator_key);
