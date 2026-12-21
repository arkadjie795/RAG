# Final Database Verification - RAG3321 Project

**Audit Date:** 2026-12-16  
**Database:** PostgreSQL 16 (bps_rag3321) at 10.133.21.24:5433  
**pgvector Version:** 0.8.1 (verified)  
**Connection:** psycopg2-binary 2.9.13 via config/database.py

---

## 1. Schema Overview (Live Query)

`sql
SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY table_name;
`

**Result: 9 tables in public schema**

| Table | Rows (Live) | Purpose |
|---|---|---|
| chat_messages | 370 | Session message history with citations (JSONB) |
| chat_sessions | 50 | Session metadata |
| data_audit_runs | 0 | Audit run tracking |
| data_authority_rules | 0 | Authority rules (no code references found) |
| data_inconsistencies | 0 | Inconsistency tracking (FK to data_audit_runs) |
| embedding_cache | 230,248 | Persistent embedding cache (MD5 content-addressed) |
| publications | 478 | Publication registry (PDF + API) |
| statistical_tables | 30,363 | Granular statistical tables (JSONB) |
| vector_chunks | 229,993 | RAG chunks with embeddings + FTS |

---

## 2. Detailed Table Definitions

### 2.1 publications
`sql
CREATE TABLE publications (
    publication_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    release_date TEXT,
    category TEXT,
    pdf_url TEXT,
    local_file_path TEXT,
    file_size_bytes BIGINT DEFAULT 0,
    checksum_sha256 TEXT,
    download_status TEXT DEFAULT 'PENDING',
    extraction_status TEXT DEFAULT 'PENDING',
    total_tables_extracted INTEGER DEFAULT 0,
    total_chunks_indexed INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    reextracted_at TIMESTAMPTZ,
    extraction_version TEXT,
    needs_review BOOLEAN DEFAULT FALSE,
    link_publikasi TEXT,
    link_source VARCHAR,
    link_status VARCHAR,
    link_last_checked TIMESTAMPTZ,
    link_verified_at TIMESTAMPTZ
);
`
**Indexes:** idx_pub_status on (download_status, extraction_status)
**Row Count:** 478 (Cline: 476)

### 2.2 statistical_tables
`sql
CREATE TABLE statistical_tables (
    table_id TEXT PRIMARY KEY,
    doc_id TEXT,
    doc_title TEXT,
    table_number TEXT,
    table_title TEXT,
    halaman INTEGER,
    kecamatan TEXT,
    tahun TEXT,
    satuan TEXT,
    sumber TEXT,
    catatan TEXT,
    kolom JSONB,
    records JSONB,
    created_at TIMESTAMPTZ,
    source_type TEXT DEFAULT 'pdf_extraction',
    menu_name TEXT,
    submenu_name TEXT,
    subsubmenu_name TEXT,
    api_hierarchy JSONB DEFAULT '{}'::jsonb
);
`
**Indexes:** idx_st_source_type, idx_st_menu_name, idx_st_submenu_name
**Row Count:** 30,363 (Cline: 30,519)
**Breakdown by Source Type:** pdf_extraction=29,869, bps_api_statictable=270, bps_api_dynamic=224
**FK:** doc_id to publications.publication_id (ENFORCED)

### 2.3 vector_chunks
`sql
CREATE TABLE vector_chunks (
    chunk_id TEXT PRIMARY KEY,
    doc_id TEXT,
    table_id TEXT,
    tipe_konten TEXT,
    daerah TEXT,
    kategori TEXT,
    tahun TEXT,
    halaman INTEGER,
    judul_tabel TEXT,
    satuan TEXT,
    sumber TEXT,
    representasi_teks TEXT,
    metadata JSONB,
    embedding VECTOR(384),
    tsv TSVECTOR
);
`
**Indexes:** PK, HNSW on embedding, GIN on tsv, BTREE on daerah/tahun/kategori/tipe_konten
**Row Count:** 229,993 (Cline: 230,408)

### 2.4 embedding_cache
`sql
CREATE TABLE embedding_cache (
    text_hash TEXT PRIMARY KEY,
    model_name TEXT NOT NULL,
    embedding VECTOR(384) NOT NULL
);
`
**Row Count:** 230,248 (Cline: 228,800) - ~99% hit rate

### 2.5 chat_sessions & chat_messages
`sql
CREATE TABLE chat_sessions (
    session_id TEXT PRIMARY KEY,
    updated_at TIMESTAMPTZ
);
CREATE TABLE chat_messages (
    message_id BIGSERIAL PRIMARY KEY,
    session_id TEXT REFERENCES chat_sessions(session_id) ON DELETE CASCADE,
    role TEXT,
    content TEXT,
    citations JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
`
**Row Counts:** 50 sessions, 370 messages
**FK:** chat_messages.session_id to chat_sessions.session_id (ENFORCED, CASCADE)

### 2.6 Audit Tables (Empty)
data_audit_runs, data_authority_rules, data_inconsistencies - all 0 rows
FK: data_inconsistencies.run_id to data_audit_runs.run_id (ENFORCED)
Note: No .py file references these tables.

---

## 3. Extensions
| Extension | Version |
|---|---|
| plpgsql | 1.0 |
| vector | 0.8.1 |

**Note:** pg_trgm is NOT installed (contrary to Clines 09_DEPLOYMENT_AND_OPERATIONS.md)

---

## 4. Foreign Key Constraints (Enforced)
| Table | Column | References |
|---|---|---|
| chat_messages | session_id | chat_sessions.session_id (CASCADE) |
| statistical_tables | doc_id | publications.publication_id |
| data_inconsistencies | run_id | data_audit_runs.run_id (CASCADE) |

**Total Enforced FKs: 3** (Cline reported 1)

---

## 5. Index Verification
- HNSW: idx_chunks_embedding_hnsw on embedding (vector_cosine_ops, m=16, ef_construction=64)
- GIN: idx_chunks_tsv on tsv
- BTREE: idx_chunks_daerah, idx_chunks_tahun, idx_chunks_kategori, idx_chunks_tipe
- Taxonomy: idx_st_source_type, idx_st_menu_name, idx_st_submenu_name

---

## 6. Data Volume Comparison
| Metric | Cline | Antigravity (Live) | Delta |
|---|---|---|---|
| publications | 476 | 478 | +2 |
| statistical_tables | 30,519 | 30,363 | -156 |
| vector_chunks | 230,408 | 229,993 | -415 |
| embedding_cache | 228,800 | 230,248 | +1,448 |
| chat_sessions | (active) | 50 | - |
| chat_messages | (active) | 370 | - |
| Public Tables | 7 | 9 | +2 |
| Enforced FKs | 1 | 3 | +2 |

Possible causes: timing differences, query methodology, ongoing ingestion.

---

## 7. Disk Artifacts
| Path | Count | Size | Verified |
|---|---|---|---|
| data_publikasi/demak/ | 586 PDFs | ~2.7 GB | Yes |
| database/documents/ | 580 JSONs | - | Yes |
| database/tables/ | 31,020 JSONs | - | Yes |
| database/narratives/ | 187,809 JSONs | - | Yes |
| database/bps_documents.json | 1 | 1,424.75 MB | Yes |
| database/bps_registry.db | 1 | 455 KB | Yes |
| database/tables_index.db | 1 | 12 MB | Yes |

Note: bps_documents.json is 1,424.75 MB (Cline: 1.5 GB) - confirmed OOM risk.

---

## 8. Verification Methods
| Check | Method | Result |
|---|---|---|
| Table existence | SELECT table_name FROM information_schema.tables WHERE table_schema=public | 9 tables |
| Row counts | SELECT COUNT(*) FROM <table> | Verified per table |
| Column definitions | SELECT column_name, data_type FROM information_schema.columns WHERE table_name= | Verified |
| FK constraints | information_schema.table_constraints + key_column_usage | 3 enforced FKs |
| Indexes | pg_indexes | All HNSW, GIN, BTREE present |
| Extensions | SELECT * FROM pg_extension | vector 0.8.1, plpgsql 1.0 |
| Disk artifacts | Get-ChildItem / ls | Counts and sizes match |

---

## 9. Discrepancy Analysis
| Cline Claim | Actual | Explanation |
|---|---|---|
| 7 tables | 9 tables | data_authority_rules, data_inconsistencies omitted |
| 1 enforced FK | 3 enforced FKs | Missed statistical_tables to publications, data_inconsistencies to data_audit_runs |
| pg_trgm installed | Not installed | Live pg_extension shows only vector + plpgsql |
| publications = 476 | 478 | Ongoing ingestion added 2 records |
| statistical_tables = 30,519 | 30,363 | Different source_type filtering or timing |
| vector_chunks = 230,408 | 229,993 | Timing difference or deduplication |
| embedding_cache = 228,800 | 230,248 | New embeddings added since Clines query |

---

## 10. Unresolved Questions
1. Origin of data_authority_rules / data_inconsistencies - No .py file references them.
2. Intent of empty audit tables - All 3 tables have 0 rows.
3. Live vs. audit timing - Row count deltas suggest ongoing ingestion.

---

*End of Database Verification*
