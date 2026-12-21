# Database Audit

## DBMS & Verified Version
- PostgreSQL: 16 (server at 10.133.21.24:5433)
- pgvector: 0.8.1 (verified via SELECT extversion FROM pg_extension WHERE extname='vector')
- Database Name: bps_rag3321
- Connection: psycopg2-binary 2.9.13 with 10s timeout

## Schema Overview

### Core Tables (7 tables in public schema)

| Table | Rows | Purpose | Key Indexes |
|-------|------|---------|-------------|
| publications | 476 | Publication registry (PDF + API) | PK publication_id, idx download_status, extraction_status |
| statistical_tables | 30,519 | Granular statistical tables (JSONB) | PK table_id, idx source_type, menu_name, submenu_name |
| vector_chunks | 230,408 | RAG chunks with embeddings + FTS | PK chunk_id, HNSW embedding, GIN tsv, BTREE daerah/tahun/kategori/tipe_konten |
| embedding_cache | 228,800 | Persistent embedding cache (MD5 key) | PK text_hash |
| chat_sessions | (active) | Session metadata | PK session_id |
| chat_messages | (active) | Message history with citations | FK session_id, created_at |
| data_audit_runs | (audit) | Audit run tracking | — |

## Data Volumes (Live Query - 2026-12-16)

| Table | Count | Notes |
|-------|-------|-------|
| publications | 476 | 476 official BPS publications indexed |
| statistical_tables | 30,519 | Includes PDF + API static (270) + API dynamic (226) |
| vector_chunks | 230,408 | Row-level table chunks + narrative paragraphs |
| embedding_cache | 228,800 | Near 1:1 with unique chunk texts (~99% hit rate) |

## Relationships

publications (PK: publication_id)
    statistical_tables.doc_id (many-to-one, app-level)
    vector_chunks.doc_id (many-to-one, app-level)

statistical_tables (PK: table_id)
    vector_chunks.table_id (many-to-one, for table chunks)

chat_sessions (PK: session_id)
    chat_messages.session_id (enforced FK with ON DELETE CASCADE)

**Note**: FK constraints not enforced for publication to tables/chunks (app-level via ON CONFLICT upserts). Only chat_messages to chat_sessions has enforced FK.

## Indexes (Verified via pg_indexes)

| Index | Table | Type | Columns | Purpose |
|-------|-------|------|---------|---------|
| idx_chunks_embedding_hnsw | vector_chunks | HNSW | embedding (vector_cosine_ops) | Sub-5ms cosine similarity |
| idx_chunks_tsv | vector_chunks | GIN | tsv | Full-text search (indonesian) |
| idx_chunks_daerah | vector_chunks | BTREE | daerah | Metadata pre-filter |
| idx_chunks_tahun | vector_chunks | BTREE | tahun | Metadata pre-filter |
| idx_chunks_kategori | vector_chunks | BTREE | kategori | Metadata pre-filter |
| idx_chunks_tipe | vector_chunks | BTREE | tipe_konten | Metadata pre-filter |
| idx_st_source_type | statistical_tables | BTREE | source_type | API vs PDF separation |
| idx_st_menu_name | statistical_tables | BTREE | menu_name | Taxonomy filter |
| idx_st_submenu_name | statistical_tables | BTREE | submenu_name | Taxonomy filter |

## Migration History (Non-Destructive)

All use ALTER TABLE ... ADD COLUMN IF NOT EXISTS:
1. Base schema: publications, statistical_tables, vector_chunks, embedding_cache
2. Chat tables: chat_sessions, chat_messages (scripts/create_chat_tables.py)
3. Audit columns: publications.reextracted_at, extraction_version, needs_review
4. Link columns: publications.link_publikasi, link_source, link_status, link_last_checked, link_verified_at
5. API Taxonomy: statistical_tables.source_type, menu_name, submenu_name, subsubmenu_name, api_hierarchy (+ indexes)
6. Vector indexes: idx_chunks_embedding_hnsw (HNSW), idx_chunks_tsv (GIN) via ensure_vector_search_indexes()

## Vector Search Configuration

- HNSW Index (cosine similarity) with m=16, ef_construction=64
- Runtime tuning: SET LOCAL hnsw.ef_search = 300 (configurable via HYBRID_EF_SEARCH)

## Full-Text Search Configuration

- tsvector generated on insert/upsert: to_tsvector('indonesian', representasi_teks)
- GIN Index: CREATE INDEX idx_chunks_tsv ON vector_chunks USING gin (tsv)
- Query: tsv @@ to_tsquery('indonesian', 'penduduk | demak | 2024')

## Data Quality Observations

| Aspect | Status | Evidence |
|--------|--------|----------|
| Statistical symbol preservation | VERIFIED | table_cleaner.py parses - as NIL (not 0), 0 as ZERO, 0,0 as NEGLIGIBLE |
| Indonesian number format | VERIFIED | 1.234,56 parsing in json_builder.py, data_viewer.py |
| Duplicate prevention | VERIFIED | Registry is_already_downloaded() + ON CONFLICT upserts |
| Embedding deduplication | VERIFIED | 228,800 cache entries for 230,408 chunks (~99% hit rate) |
| API vs PDF separation | VERIFIED | source_type column + _valid_table_sql() filtering |
| Taxonomy completeness | PARTIAL | Menu/Submenu/Subsubmenu populated for API tables; NULL for PDF tables |

## Local Storage Artifacts (Disk)

| Path | Files | Size | Purpose |
|------|-------|------|---------|
| database/chroma_store/ | 7 | ~MB | ChromaDB persistent fallback |
| database/documents/ | 580 | - | Per-document JSON (1 PDF = 1 file) |
| database/tables/ | 31,020 | - | Per-table JSON (granular) |
| database/narratives/ | 187,809 | - | Per-narrative JSON |
| database/bps_documents.json | 1 | 1.5 GB | Master catalog (legacy, memory risk) |
| database/bps_registry.db | 1 | 455 KB | SQLite publication registry |
| database/tables_index.db | 1 | 12 MB | Legacy SQLite table catalog |

## Known Limitations

1. No enforced FK between publications and statistical_tables/vector_chunks (app-level only)
2. bps_documents.json (1.5 GB) loaded fully in memory by doc_store.py - OOM risk
3. SQLite fallback in vector_store.py does O(N) scan - 15-40s for 300k vectors
4. Chat tables lack partitioning - may grow unbounded
5. No automated vacuum/analyze schedule for PostgreSQL (rely on autovacuum)