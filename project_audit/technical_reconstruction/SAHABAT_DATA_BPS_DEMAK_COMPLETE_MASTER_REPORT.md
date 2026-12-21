# Sahabat Data BPS Demak (RAG3321) — Complete Technical Master Report

**Organization:** Badan Pusat Statistik (BPS) Kabupaten Demak (Region Code: `3321`)  
**System Name:** Sahabat Data BPS Demak & Data Command Center (`RAG3321`)  
**Document Date:** 2026-12-19  
**Repository Root:** `c:\Users\arkadjie\Documents\Documents\MAGANG BOSSS\IT\RAG`  
**Git Branch:** `main...origin/main` (HEAD `2e402c1` + verified Phases 2–5 working changes)  
**Primary Audience:** Software Architects, Backend/RAG/Frontend Engineers, Security Auditors, DevOps Operators, Internship Evaluators  

> **Honesty & Evidence Boundary:**  
> Live PostgreSQL (`10.133.21.24:5433`) timed out from the current non-intranet audit host (`TimeoutError` in `5010.2ms` on 2026-12-19). Therefore, live database row counts (`478` publications, `30,363` statistical tables, `229,993` vector chunks, `230,248` embedding cache rows) are cited from the prior live audit ([project_audit/16_FINAL_DATABASE_VERIFICATION.md](../16_FINAL_DATABASE_VERIFICATION.md), 2026-12-16), while all code, schema, security, frontend, ingestion, and mocked E2E RAG behaviors are verified directly from source and live offline execution (`183/183` Python offline tests + `13/13` frontend tests).

---

## Table of Contents

- [PART I — PROJECT OVERVIEW (Sections 1–6)](#part-i--project-overview)
- [PART II — SYSTEM ARCHITECTURE (Sections 7–14)](#part-ii--system-architecture)
- [PART III — DATABASE AND DATA MANAGEMENT (Sections 15–23)](#part-iii--database-and-data-management)
- [PART IV — DOCUMENT INGESTION AND PROCESSING (Sections 24–34)](#part-iv--document-ingestion-and-processing)
- [PART V — RAG IMPLEMENTATION (Sections 35–49)](#part-v--rag-implementation)
- [PART VI — API AND FRONTEND (Sections 50–59)](#part-vi--api-and-frontend)
- [PART VII — SECURITY (Sections 60–71)](#part-vii--security)
- [PART VIII — TESTING AND VALIDATION (Sections 72–85)](#part-viii--testing-and-validation)
- [PART IX — DEPLOYMENT AND OPERATIONS (Sections 86–97)](#part-ix--deployment-and-operations)
- [PART X — REBUILD FROM ZERO (Sections 98–110)](#part-x--rebuild-from-zero)
- [PART XI — FINAL EVALUATION (Sections 111–119)](#part-xi--final-evaluation)
- [PART XII — APPENDICES (Sections 120–128)](#part-xii--appendices)

---

# PART I — PROJECT OVERVIEW

### 1. Project Identity and Background
- **Project Name:** Sahabat Data BPS Kabupaten Demak (`RAG3321`).
- **Official Domain:** BPS Kabupaten Demak statistical publications (`demakkab.bps.go.id`) and BPS Web API (`webapi.bps.go.id`, domain `3321`).
- **Purpose:** Dual-portal conversational AI retrieval system combining a **Public Chatbot Portal** (`/`) for citizens, researchers, and students with an **Admin Command Center** (`/admin/*`) for BPS staff to ingest publications, inspect extracted tables, audit cross-publication data consistency, and monitor system health.

### 2. Problems Addressed
1. **Fragmented Statistical Archives:** Hundreds of multi-page PDF publications and separate BPS Web API tables make manual lookup slow across 14 Demak kecamatan and multiple reference years.
2. **Table Parsing Fragility:** BPS PDFs contain multi-level merged headers, watermark noise, Indonesian decimal formatting (`12.345,67`), meaningful statistical nil symbols (`-` vs `0` vs `...`), and scanned/vector-flattened pages.
3. **LLM Hallucination Risk:** General LLMs fabricate official statistics or leadership names unless constrained to verified BPS context with explicit source citations and abstention rules.
4. **Cross-Publication Discrepancies:** Values between older/newer PDFs and BPS Web API tables can diverge, requiring automated consistency auditing and admin authority overrides.

### 3. Objectives and Scope
- **In Scope:** End-to-end automated ingestion (PDF scraping + BPS Web API), PDF/OCR/table extraction, row-to-text chunking, 384-dim multilingual embeddings, PostgreSQL + pgvector hybrid search (HNSW + GIN FTS + RRF), multi-provider LLM orchestration, SSE streaming, conversation memory, admin explorer/audit UI, and Docker deployment.
- **Out of Scope:** External public-internet multi-tenant SaaS scaling, automated CI/CD pipelines, and direct modification of upstream BPS Demak portal/SIPETRA servers.

### 4. Functional and Non-Functional Requirements
- **Functional:** (a) Dual-mode query routing (fast conversational vs. grounded RAG); (b) Entity extraction for all 14 Demak kecamatan and years (`2010–2029`); (c) Citation attribution linking back to PDF files & pages; (d) Admin ingestion trigger/stop/targeted resync; (e) 4-detector consistency & chat blind-spot audit with authority rule overrides.
- **Non-Functional:** Sub-second local vector/entity preprocessing; graceful degradation on DB outage (`503` / SSE `error` without fabricating answers); non-destructive schema initialization (`CREATE TABLE IF NOT EXISTS`); strict preservation of BPS statistical semantics (`0` ≠ `NIL`).

### 5. System Boundaries and Assumptions
- **Database Boundary:** Assumes PostgreSQL 16 + `pgvector 0.8.1` hosted on BPS intranet (`10.133.21.24:5433/bps_rag3321`).
- **External APIs:** Google Gemini / Groq / OpenAI (cloud) or local Ollama (`http://localhost:11434`); BPS Web API (`webapi.bps.go.id`); SIPETRA OAuth2 SSO (`https://bpsdemak.com`).
- **Deployment Boundary:** Single-worker Uvicorn process in Docker (`rag3321-web`) or local dev launcher (`run_dashboard.bat` / `run_dashboard.sh`).

### 6. Project Development History and Phases
1. **Baseline & Forensic Reconstruction (Phase 1, 2026-12-16..19):** Audited prior Cline documentation (`00`–`16`), repaired `04_SYSTEM_ARCHITECTURE.md` & `13_DEPLOYMENT_AND_OPERATIONS.md`, rewrote `12_TESTING_AND_VALIDATION.md`, and created `14`–`16`, `MASTER_RECONSTRUCTION_GUIDE.md`, and audit registries.
2. **Stabilization & Security Hardening (Phases 2–4, 2026-12-19):** Resolved `chatbot/rag_feeder.py` git conflict & `UU` index state, removed duplicate `LLM_PROVIDER` in `chatbot/config.py`, added `pymupdf` & `rapidocr-onnxruntime` to `requirements.txt`, implemented HS256 JWT signing/expiry/revocation & OAuth2 CSRF `state`, protected sensitive admin endpoints, removed hardcoded credential fallbacks, fixed `DatabaseUnavailableError` (`503` / SSE `error`), and aligned Groq model ordering & missing-key errors.
3. **Final Verification & Consolidation (Current Phase, 2026-12-19):** Verified offline tests (`183/183` Python + `13/13` JS + `vite build`), documented live intranet TCP timeout honestly, and consolidated all findings into this Master Report.

---

# PART II — SYSTEM ARCHITECTURE

### 7. Overall System Architecture
```text
+-------------------------------------------------------------------+
|               Vue 3 + Tailwind SPA (frontend/dist/)               |
|  Public Chat (/)  |  Admin Hub (/admin/ingestion, data, audit...) |
+---------------------------------+---------------------------------+
                                  | HTTP REST + SSE (/api/*)
+---------------------------------v---------------------------------+
|                 FastAPI Unified Server (chatbot/api.py)           |
|  Routers: /api/auth | /api/ingestion | /api/data | /api/system    |
|           /api/audit | Public /api/chat, /api/chat/stream         |
+------+------------------------+-------------------------+---------+
       |                        |                         |
       v                        v                         v
+--------------+     +--------------------+     +-------------------+
|  LLMClient   |     |  RAGFeeder &       |     | ETL / Audit       |
| Gemini/Groq/ |     |  HybridRetriever   |     | main.py, PDF/OCR, |
| OpenAI/Ollama|     |  Embedder (384d)   |     | BPS API, Audit    |
+--------------+     +---------+----------+     +---------+---------+
                               |                          |
                               v                          v
+-------------------------------------------------------------------+
|      PostgreSQL 16 + pgvector 0.8.1 (10.133.21.24:5433)           |
|  9 Tables | HNSW (ef_search=300) | GIN tsv | RRF (k=60.0)         |
|  + Local Storage: data_publikasi/, database/tables/, logs/        |
+-------------------------------------------------------------------+
```

### 8. Component Architecture
- **Web & API Layer:** `chatbot/api.py` + 5 modular routers in `api/routers/`.
- **Chatbot & Orchestration:** `chatbot/bot.py` (`BPSChatbot`), `chatbot/rag_feeder.py` (`RAGFeeder`), `chatbot/memory.py` (`SessionManager`, `ChatSession`), `chatbot/llm_client.py` (`LLMClient`), `chatbot/prompt_templates.py`.
- **Retrieval & Vectorization:** `modules/retrieval/hybrid_search.py` (`HybridRetriever`), `modules/retrieval/entity_dictionary.py` (`DemakEntityExtractor`), `modules/vectorization/embedder.py` (`VectorEmbedder` / `BPSEmbedder`).
- **Ingestion & Extraction:** `main.py` (`BPSPipelineOrchestrator`), `modules/ingestion/`, `modules/extraction/`, `modules/structuring/`.
- **Persistence & Audit:** `config/database.py`, `modules/storage/`, `modules/audit/`.

### 9. Backend Architecture
FastAPI (`chatbot/api.py:97-130`) initializes a singleton `BPSChatbot` in its `lifespan` context manager (pre-warming the SentenceTransformer model in a background thread) and idempotently invokes `AuditStore().ensure_audit_schema()` when `DB_CONNECTION` is PostgreSQL. Five `APIRouter` modules are mounted alongside top-level `/api/chat`, `/api/chat/stream`, `/api/session/{session_id}`, `/api/health`, `/auth/callback`, and SPA static fallback `/{full_path:path}`.

### 10. Frontend Architecture
Single-page application built with Vue `3.5.42`, Vue Router `4.6.4`, Tailwind CSS `3.4.17`, and Vite `8.3.0` (`frontend/package.json`). Two layouts (`PublicLayout.vue`, `AdminLayout.vue`) separate public chat (`PublicChatView.vue`) from 6 admin views (`AdminLoginView`, `IngestionHubView`, `DataExplorerView`, `DataAuditView`, `VectorObservabilityView`, `SystemLogsView`). A `router.beforeEach` guard handles `?token=` SSO handover and enforces `localStorage` token presence for `requiresAuth: true` admin routes (`frontend/src/router.js:102-125`).

### 11. Data Flow
1. **Ingestion Flow:** `BPSPublicationScraper` / `BPSWebApiClient` → `PDFExtractionPipeline` (`pdfplumber`, `PyMuPDF`, `RapidOCR`) → `TableCleaner` → `JSONStructureBuilder` → `VectorEmbedder` (384-dim, MD5 cache) → PostgreSQL (`publications`, `statistical_tables`, `vector_chunks`, `embedding_cache`) + disk JSON (`database/tables/`).
2. **Query Flow:** User prompt → `POST /api/chat/stream` (or `/api/chat`) → `BPSChatbot` intent check → follow-up resolution → `HybridRetriever` (dense HNSW + lexical GIN + RRF `k=60`) → `RAGFeeder` (table JSON preview + pub links + authority overrides) → `LLMClient` → grounded answer + citations → `ChatSession` persistence.

### 12. Request Lifecycle
- **Public Chat SSE:** Client calls `streamPublicChatMessage()` → FastAPI streams `status` → `metadata` (mode, citations, timings) → `token` chunks → `done` (or `error` `DB_UNAVAILABLE` if PostgreSQL is unreachable). If streaming fails, `PublicChatView.vue` falls back to `POST /api/chat`, which returns JSON (`200` on success, `503` on DB outage).
- **Authenticated Admin Request:** `api.js` injects `Authorization: Bearer <token>` from `localStorage` → `check_ingestion_auth()` verifies HS256 JWT signature, `exp`, `_REVOKED_JTIS`, and admin `role` → router executes DB/audit/ingestion logic.

### 13. Technology Stack and Dependencies
- **Backend:** Python `3.11`/`3.12`, FastAPI `>=0.110.0`, Uvicorn `>=0.28.0`, Pydantic `>=2.6.0`, Pydantic Settings `>=2.2.0`, HTTPX `>=0.27.0`, Loguru `>=0.7.2`.
- **Extraction & OCR:** `pdfplumber>=0.10.4`, `pymupdf>=1.24.0`, `rapidocr-onnxruntime>=1.3.0`, `pypdf>=4.1.0`, `pdfminer.six>=20231228`, `pandas>=2.2.1`, `numpy>=1.26.4`, `openpyxl>=3.1.2`.
- **NLP & Vector:** `sentence-transformers>=2.5.1`, `torch>=2.2.0` (CPU wheel in Docker), `tiktoken>=0.6.0`.
- **Database:** PostgreSQL 16, `pgvector>=0.2.5` (server `0.8.1`), `psycopg2-binary>=2.9.9`, SQLite (`bps_registry.db`), `chromadb>=0.4.24` (legacy).
- **Frontend:** `vue ^3.5.42`, `vue-router ^4.6.4`, `lucide-vue-next ^1.0.0`, `@lucide/vue ^1.49.0`, `tailwindcss ^3.4.17`, `vite ^8.3.0`.

### 14. Directory and File Structure
Key directories: `api/routers/` (5 routers), `chatbot/` (9 Python modules), `config/` (`settings.py`, `database.py`), `modules/` (`audit/`, `extraction/`, `ingestion/`, `retrieval/`, `storage/`, `structuring/`, `vectorization/`), `frontend/src/` (layouts, views, components, lib), `frontend/tests/` (2 JS test files), `tests/` (24 Python test files including `benchmarks/`), `database/`, `data_publikasi/`, `logs/`, and `project_audit/technical_reconstruction/`. Full inventory: [01_COMPLETE_DIRECTORY_STRUCTURE.md](01_COMPLETE_DIRECTORY_STRUCTURE.md) and [16_SOURCE_REFERENCE_INDEX.md](16_SOURCE_REFERENCE_INDEX.md).

---

# PART III — DATABASE AND DATA MANAGEMENT

### 15. PostgreSQL Architecture
PostgreSQL 16 (`bps_rag3321`, configured host `10.133.21.24:5433`) serves as the single unified store for publication registries, granular JSONB statistical tables, 384-dim pgvector embeddings, Indonesian full-text search vectors, MD5 embedding cache, conversation history, and data consistency audit records.

### 16. Database Schemas and Tables
Defined in `modules/storage/postgres_schema.sql` (lines 9–176), `chatbot/memory.py`, and `project_audit/16_FINAL_DATABASE_VERIFICATION.md`:

| Table | Primary Key | Key Columns & Types | Verified Live Rows (2026-12-16) |
|---|---|---|---:|
| `publications` | `publication_id` (`TEXT`) | `title`, `release_date`, `category`, `pdf_url`, `local_file_path`, `checksum_sha256`, `download_status`, `extraction_status`, `link_publikasi` | 478 |
| `statistical_tables` | `table_id` (`TEXT`) | `doc_id` (FK -> `publications`), `table_title`, `halaman`, `kecamatan`, `tahun`, `satuan`, `kolom` (`JSONB`), `records` (`JSONB`), `source_type`, `menu_name`, `submenu_name`, `subsubmenu_name`, `api_hierarchy` (`JSONB`) | 30,363 |
| `vector_chunks` | `chunk_id` (`TEXT`) | `doc_id`, `table_id`, `tipe_konten`, `daerah`, `kategori`, `tahun`, `halaman`, `judul_tabel`, `representasi_teks`, `metadata` (`JSONB`), `embedding` (`VECTOR(384)`), `tsv` (`TSVECTOR`) | 229,993 |
| `embedding_cache` | `text_hash` (`TEXT`) | `model_name`, `embedding` (`VECTOR(384)`), `created_at` | 230,248 |
| `chat_sessions` | `session_id` (`TEXT`) | `created_at`, `updated_at` | 50 |
| `chat_messages` | `message_id` (`SERIAL`) | `session_id`, `role`, `content`, `citations` (`JSONB`), `created_at` | 370 |
| `data_audit_runs` | `run_id` (`TEXT`) | `started_at`, `finished_at`, `status`, `trigger_type`, `total_tables_scanned`, `total_findings`, `open_findings` | 0 |
| `data_inconsistencies` | `finding_id` (`TEXT`) | `run_id` (FK -> `data_audit_runs`), `finding_fingerprint`, `finding_type`, `severity`, `indicator_key`, `tahun`, `kecamatan`, `doc_id_a/b`, `table_id_a/b`, `value_a/b`, `status` | 0 |
| `data_authority_rules` | `rule_id` (`TEXT`) | `indicator_key`, `tahun`, `kecamatan`, `preferred_doc_id`, `preferred_table_id`, `reason`, `is_active` | 0 |

### 17. Entity Relationships
- `statistical_tables.doc_id` → `publications.publication_id` (`ON DELETE CASCADE`).
- `vector_chunks.doc_id` / `vector_chunks.table_id` logically reference `publications` and `statistical_tables`.
- `chat_messages.session_id` → `chat_sessions.session_id`.
- `data_inconsistencies.run_id` → `data_audit_runs.run_id` (`ON DELETE CASCADE`).

### 18. pgvector Configuration
- Extension: `CREATE EXTENSION IF NOT EXISTS vector;` (`postgres_schema.sql:6`), live server version `0.8.1` (`16_FINAL_DATABASE_VERIFICATION.md:5`).
- Vector column: `embedding vector(384)` using cosine distance operator `<=>`.

### 19. Vector Indexes and Search Configuration
- `idx_chunks_embedding_hnsw` (`USING hnsw (embedding vector_cosine_ops)`).
- Runtime search parameter: `SET LOCAL hnsw.ef_search = 300;` (`chatbot/config.py:49`, `modules/retrieval/hybrid_search.py:159`), candidate limit `HYBRID_CANDIDATE_LIMIT = 50`.
- B-tree filter indexes on `daerah`, `tahun`, `kategori`, `tipe_konten`, plus `idx_st_*` and `idx_pub_status`.

### 20. Full-Text Search
- `vector_chunks.tsv` (`TSVECTOR`) indexed via `idx_chunks_tsv` (`USING gin (tsv)`).
- Lexical scoring uses `ts_rank_cd` combined with `vector_cosine_ops` rank in SQL CTEs (`modules/retrieval/hybrid_search.py`).

### 21. Data Models
Relational records store structured payloads in `JSONB` (`statistical_tables.kolom`, `statistical_tables.records`, `statistical_tables.api_hierarchy`, `vector_chunks.metadata`, `chat_messages.citations`, `data_inconsistencies.details`), enabling schema-flexible BPS table grids without EAV join overhead.

### 22. Database Connection and Pooling
- `config/database.py`: `get_db_connection()` wraps `psycopg2.connect(..., connect_timeout=settings.DB_TIMEOUT)` (default `10`s); `get_db_cursor(commit=False)` guarantees cursor & connection closure in `finally`.
- Phase 4 addition: `DatabaseUnavailableError` and `is_db_connection_error()` detect `OperationalError`/`InterfaceError`/timeouts cleanly.
- No global `ThreadedConnectionPool` is configured (connections are short-lived per request).

### 23. Data Integrity and Backup Procedures
- `PostgresMigrator` (`modules/storage/postgres_migrator.py`) executes `postgres_schema.sql` idempotently (`IF NOT EXISTS`).
- Backups require `pg_dump -Fc` of `bps_rag3321` plus filesystem archives of `data_publikasi/`, `database/tables/`, `database/bps_registry.db`, and `.env` (outside git).

---

# PART IV — DOCUMENT INGESTION AND PROCESSING

### 24. BPS Publication Sources
1. **BPS Kabupaten Demak Portal (`https://demakkab.bps.go.id/id/publication`):** Publication catalogs & PDFs (`BPSPublicationScraper`).
2. **Official BPS Web API (`https://webapi.bps.go.id/v1/api/`, `domain=3321`):** Static HTML tables & dynamic time-series tables with 3-tier hierarchy (`menu_name`, `submenu_name`, `subsubmenu_name`) via `BPSWebApiClient` (`modules/ingestion/bps_api_client.py`).

### 25. Document Acquisition
`BPSPublicationScraper` and `BPSWebApiClient` track downloaded files and SHA-256 checksums in SQLite (`database/bps_registry.db` via `PublicationRegistry`) and PostgreSQL `publications`. `BPSWebApiClient` chunks multi-year dynamic queries in 3-year windows, retries HTTP `429` rate limits, and redacts `key=` from logs.

### 26. PDF Processing
`PDFExtractionPipeline` (`modules/extraction/pdf_pipeline.py`) processes 100% of pages (`MAX_EXTRACT_PAGES = None`), orchestrating `BPSTableExtractor` (`pdfplumber`) and `BPSTextExtractor` (`PyMuPDF` / `pypdf`).

### 27. OCR Pipeline
When digital extraction yields zero/low tables or `force_ocr_fallback=True` detects vector-flattened PDFs (`BPSOCRHandler.is_document_flattened`), `BPSOCRHandler` (`modules/extraction/ocr_handler.py`) renders pages via `PyMuPDF` (`fitz`) and runs `rapidocr_onnxruntime`, filtering watermark boxes while preserving single-letter uppercase headers (`L`/`P`).

### 28. Table Extraction
`BPSTableExtractor` (`modules/extraction/table_extractor.py`) handles ruled InDesign tables, semi-bordered tables, splits collapsed numeric columns, extracts multi-line BPS captions (`Tabel X.Y ...`), and propagates multi-level headers (`HEADER_MAX_SCAN_ROWS = 4`).

### 29. Data Cleaning and Normalization
`TableCleaner` (`modules/extraction/table_cleaner.py`) distinguishes `ValueStatus` (`NORMAL`, `ZERO`, `NIL` for `-`/`...`/`NA`, `TEXT`), parses Indonesian/English decimals, strips watermark fragments, and rejects narrative-fragment false positives.

### 30. Chunking Strategy
`JSONStructureBuilder` (`modules/structuring/json_builder.py`) builds structured table JSON (`database/tables/<table_id>.json`) and synthesizes row-to-text chunks plus narrative chunks (`CHUNK_SIZE = 500`, `CHUNK_OVERLAP = 50` in `config/settings.py:64-65`).

### 31. Metadata Generation
Each chunk carries `dokumen_id`, `dokumen_sumber`, `tahun`, `daerah`, `kategori`, `halaman`, `judul_tabel`, `satuan`, `sumber`, `tipe_konten`, and `file_json_tabel`.

### 32. Embedding Generation
`VectorEmbedder` (`modules/vectorization/embedder.py`) loads `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384-dim) thread-safely, checks MD5 `text_hash` against PostgreSQL `embedding_cache` (falling back to in-memory cache if DB is offline), and encodes only uncached texts.

### 33. Ingestion Lifecycle
CLI (`main.py`) supports `--mode statis|all|test|api_statictable|api_dynamic|api_all`, `--pdf <path>`, and `--query <text>`. Admin UI triggers background jobs via `POST /api/ingestion/run` and targeted single-publication re-sync via `POST /api/ingestion/resync/{publication_id}` (deleting/replacing only target `doc_id` rows atomically).

### 34. Failure Handling and Recovery
Targeted resync uses atomic file overwrite (preserving existing PDF if invalid payload received) and `doc_id`-scoped DB replacement. `PublicationRegistry` (`bps_registry.db`) prevents duplicate downloads while tracking `needs_review` and `extraction_version`.

---

# PART V — RAG IMPLEMENTATION

### 35. RAG Architecture
`BPSChatbot` (`chatbot/bot.py`) coordinates intent classification, session history, `RAGFeeder` (`chatbot/rag_feeder.py`), `HybridRetriever`, `prompt_templates.py`, and `LLMClient`.

### 36. Query Preprocessing
- `is_conversational_or_greeting()` (`chatbot/bot.py:22-86`) routes greetings/vague smalltalk to Fast Conversational Mode while forcing inquiries about data, people, leadership, or indicators to RAG Mode.
- `_resolve_followup_query()` (`chatbot/bot.py:116-185`) rewrites short/contextual follow-ups using the last user query, years (`2010–2029`), and all 14 Demak kecamatan (including `'demak'`, fixed in Phase 5).
- `DemakEntityExtractor` (`modules/retrieval/entity_dictionary.py`) maps all 14 official kecamatan (`DEMAK_KECAMATAN`), year, and category hints.

### 37. Embedding Model and Configuration
`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` producing `384`-dimensional normalized vectors (`config/settings.py:62`).

### 38. Vector Retrieval
Dense retrieval executes cosine similarity `<=>` over `vector_chunks.embedding` using HNSW (`ef_search = 300`).

### 39. Full-Text Retrieval
Lexical retrieval uses PostgreSQL `tsvector` (`tsv` GIN index) and `ts_rank_cd` with Indonesian/keyword query terms.

### 40. Hybrid Retrieval
`HybridRetriever.search()` (`modules/retrieval/hybrid_search.py`) executes a single PostgreSQL CTE combining dense HNSW top-K (`HYBRID_CANDIDATE_LIMIT = 50`) and lexical FTS top-K, with optional `daerah`/`tahun` prefilters. On non-connection SQL errors it falls back to `PostgresVectorStore.search_with_prefilter()`; on connection/timeout errors (`is_db_connection_error`), it raises `DatabaseUnavailableError` immediately.

### 41. Ranking and Fusion
Reciprocal Rank Fusion (RRF) with `rrf_k = 60.0` (`1.0 / (60.0 + dense_rank) + 1.0 / (60.0 + lex_rank)`).

### 42. Context Construction
`RAGFeeder.feed_context()` (`chatbot/rag_feeder.py`):
1. Batches `_resolve_publication_links()` and `_load_table_previews_batch()` (`database/tables/*.json` first, DB fallback) to avoid N+1 queries.
2. Applies `_lookup_authority_rules()` and `_inject_authoritative_blocks()` so admin-designated authoritative tables/publications appear first with `[SUMBER RESMI PRIORITAS ADMIN BPS]`.
3. Formats context via `format_rag_context()` and returns `context_text`, `chunks`, `citations`, `total_retrieved`, and `timings` (`search_ms`, `enrich_ms`, `total_ms`).

### 43. Prompt Engineering
`chatbot/prompt_templates.py`:
- `BPS_SYSTEM_PROMPT`: Defines "Sahabat Data BPS" dual-mode persona and strict citation rules.
- `DATA_QUERY_PROMPT_TEMPLATE`: Enforces grounding in `[KONTEKS DATA BPS TERVERIFIKASI]`, bans fabricating names/numbers, enforces units and aggregation accuracy, and includes `KEAMANAN PROMPT` (Phase 5 anti-prompt-injection rule).
- `CONVERSATIONAL_PROMPT_TEMPLATE`: Handles greetings and conceptual explanations.

### 44. LLM Provider Integration
`ChatbotConfig` (`chatbot/config.py`) defaults to `LLM_PROVIDER = "gemini"` (`gemini-3.1-flash-lite`) and `GROQ_MODEL = "llama-3.1-8b-instant"`, supporting `.env` overrides across 5 providers (`gemini`, `openai`, `groq`, `ollama`, `mock`). `LLMClient` (`chatbot/llm_client.py`):
- **Gemini:** Primary + 3 backup models with per-model cooldowns (`429`→60s, `404`→300s) and SSE streaming.
- **Groq / OpenAI / Ollama:** OpenAI-compatible `/chat/completions`; Groq tries `bot_config.GROQ_MODEL` first, then `GROQ_FALLBACK_MODELS`, then built-in fallbacks; HTTP `401`/`403` fail fast with clear credential errors; missing API keys return explicit configuration errors rather than silently mocking.
- **Mock:** Explicit dry-run preview when `LLM_PROVIDER=mock`.

### 45. Answer Generation
`BPSChatbot.ask()` (sync) and `BPSChatbot.stream_ask()` (generator) assemble prompts from RAG context + `ChatSession` history and invoke `LLMClient`. On `DatabaseUnavailableError`, generation is aborted immediately so no ungrounded answer is produced.

### 46. Citation and Source Grounding
`RAGFeeder` deduplicates citations by `(doc_title, halaman, judul_tabel)` and attaches `doc_id`, `tahun`, `halaman`, `judul_tabel`, `tipe`, and `link_publikasi` for UI rendering and PDF modal linking.

### 47. Abstention and Hallucination Prevention
When `chunks == []`, `format_rag_context([])` emits `"[Tidak ada data publikasi BPS yang spesifik ditemukan untuk kata kunci ini.]"`, and `DATA_QUERY_PROMPT_TEMPLATE` instructs the LLM to state honestly that the data was not found rather than inventing figures.

### 48. Session and Conversation Handling
`SessionManager` & `ChatSession` (`chatbot/memory.py`) store up to `MAX_HISTORY_TURNS = 6` QA pairs in memory and persist to `chat_sessions`/`chat_messages` (gracefully skipping DB persistence if PostgreSQL is offline). `DELETE /api/session/{session_id}` clears both memory and DB rows.

### 49. Streaming Responses
`POST /api/chat/stream` streams Server-Sent Events (`status`, `metadata`, `token`, `done`, and `error` with `error_code: "DB_UNAVAILABLE"`).

---

# PART VI — API AND FRONTEND

### 50. FastAPI Implementation
`chatbot/api.py` mounts 5 routers (`auth`, `ingestion`, `data_viewer`, `system_telemetry`, `audit`), configures `CORSMiddleware` with explicit `ALLOWED_ORIGINS` (no wildcard `*`), serves `frontend/dist/` via `StaticFiles` (`/assets`) and `serve_spa`, and exposes OpenAPI docs at `/docs`.

### 51. API Endpoint Inventory (38 Routes Total)

| Router / Prefix | Method & Path | Auth Required | Purpose |
|---|---|---|---|
| **Core (`chatbot/api.py`)** | `POST /api/chat` | Public | Sync chat (`200` / `503` on DB outage) |
| | `POST /api/chat/stream` | Public | SSE streaming chat |
| | `DELETE /api/session/{session_id}` | Public | Clear session memory & DB history |
| | `GET /api/health` | Public | Basic container healthcheck |
| | `GET /auth/callback` | Public | Top-level OAuth2 callback alias |
| | `GET /{full_path:path}` | Public | Vue 3 SPA fallback |
| **Auth (`/api/auth`)** | `GET /me` | Public (Bearer optional) | Return authenticated user or guest status |
| | `POST /mock-login` | Dev-only (`403` in prod) | Issue HS256 JWT for local dev |
| | `GET /sipetra/redirect` | Public | Generate SIPETRA OAuth2 URL + CSRF `state` |
| | `GET /sipetra/callback`, `/callback` | Public | Validate `state`, exchange code, issue JWT |
| | `POST /logout` | Public (Bearer optional) | Revoke `jti` & clear active session |
| **Ingestion (`/api/ingestion`)** | `GET /status` | **Admin Bearer** | Job progress & logs |
| | `POST /run`, `POST /stop` | **Admin Bearer** | Start/stop background scraper/indexer |
| | `POST /resync/{publication_id}` | **Admin Bearer** | Targeted single-publication re-ingestion |
| **System (`/api/system`)** | `GET /health` | Public (redacted in prod) | DB/pgvector & LLM status |
| | `GET /vector-stats` | **Admin Bearer** | Chunk, cache, table & publication counts |
| | `POST /test-search` | **Admin Bearer** | Hybrid search playground |
| | `GET /logs` | **Admin Bearer** | Recent log lines |
| **Audit (`/api/audit`)** | `GET /summary`, `/findings`, `/findings/{id}`, `/run-status`, `/authority-rules` | **Admin Bearer** | Consistency findings & authority rules |
| | `POST /run`, `PATCH /findings/{id}`, `DELETE /authority-rules/{id}` | **Admin Bearer** | Trigger audit, triage, manage authority |
| **Data Viewer (`/api/data`)** | `GET /publications`, `/publication/{id}/tables`, `/verify`, `/conversion-preview`, `/tables`, `/table/{id}`, `/bps-tables`, `/bps-tables/{id}/cross-check` | **Admin Bearer** | Admin Data & Table Explorer JSON APIs |
| | `HEAD/GET /publication/{id}/pdf`, `GET /table/{id}/export` | Public (guarded) | Public BPS PDF inline viewer & CSV export |

### 52. Request and Response Structures
Pydantic `BaseModel` schemas validate all POST/PATCH bodies (`ChatRequest`, `MockLoginRequest`, `ScraperRunRequest`, `SearchTestRequest`, `AuditPatchRequest`). Error responses return FastAPI `{"detail": "..."}` JSON with standard HTTP `401`, `403`, `404`, `409`, `422`, `500`, and `503` status codes.

### 53. Authentication and Authorization
`create_token()` / `verify_token()` (`api/routers/auth.py`) implement HS256 JWTs signed with `_get_jwt_secret()`, enforcing `exp` and `_REVOKED_JTIS`. `check_ingestion_auth()` (`api/routers/ingestion.py`) enforces `Bearer` authentication, validates `role` (`admin`, `staff`, `editor`, `pegawai`), and disables `dev_token_bps_3321` when `APP_ENV=production`.

### 54. Frontend Architecture
Vue 3 Composition API (`<script setup>`) with Vite bundler (`frontend/vite.config.js`), Tailwind CSS (`frontend/src/style.css`), and browser `localStorage` helpers (`chatSession.js` for `pub_` public session IDs; `api.js` for `bps_admin_token`).

### 55. Components and Pages
- **Public:** `PublicLayout.vue`, `PublicChatView.vue`.
- **Admin:** `AdminLayout.vue`, `AdminLoginView.vue`, `IngestionHubView.vue`, `DataExplorerView.vue` (with 8 explorer subcomponents in `components/admin/data-explorer/`), `DataAuditView.vue` (+ `AuditFindingDrawer.vue`), `VectorObservabilityView.vue`, `SystemLogsView.vue`. All Vue components are actively referenced (0 unused components).

### 56. API Client
`frontend/src/lib/api.js` centralizes REST & SSE calls, injects `Authorization: Bearer <token>` automatically, attaches `err.status` to HTTP errors, parses JSON error details on streaming failures, flushes trailing SSE lines on stream completion, and throws on SSE `error` events.

### 57. Chat Interface
`PublicChatView.vue` supports kecamatan/year filters, streaming token display with loading status updates, automatic fallback from SSE to `POST /api/chat`, structured citation badges, and `clearChat()` session rotation (`DELETE /api/session/{id}`).

### 58. Error Handling
HTTP `401`/`403`/`404`/`422`/`429`/`500`/`503` errors are extracted from `{ detail }` / `{ message }` JSON and displayed in view error banners (`Admin*View.vue`) or inline assistant error messages (`PublicChatView.vue:305`).

### 59. Admin and Monitoring Interfaces
Provide real-time scraper job polling (`IngestionHubView`), PDF-vs-API side-by-side verification (`DataExplorerView`), 4-detector consistency triage & authority pinning (`DataAuditView`), vector search playground (`VectorObservabilityView`), and log streaming (`SystemLogsView`).

---

# PART VII — SECURITY

### 60. Threat Model
Primary assets: PostgreSQL statistical archives, admin ingestion/resync controls, audit diagnostics (including logged user queries), system logs, LLM/BPS API credentials, and OAuth2 admin sessions. Primary threats: unauthenticated admin API access, forged/unsigned tokens, CSRF on OAuth2 callback, path traversal on PDF downloads, CSV formula injection, SQL injection, prompt injection, and secret leakage.

### 61. Authentication Mechanism
Dual authentication in `api/routers/auth.py`: (1) Official **SIPETRA OAuth2 SSO** (`https://bpsdemak.com/oauth/authorize`, `/oauth/token`, `/api/user`) for production staff; (2) Local development `POST /api/auth/mock-login` explicitly gated by `is_dev_auth_enabled()` (`403` when `APP_ENV=production`).

### 62. JWT Signing, Expiry, and Revocation
Tokens are standard 3-part HMAC-SHA256 JWTs (`header.payload.signature`) validated with `hmac.compare_digest`. Claims enforce `iat`, `exp` (`ADMIN_TOKEN_TTL_SECONDS`, default `86400`s), and unique `jti`. `POST /api/auth/logout` adds `jti` to `_REVOKED_JTIS` and removes the session from `_ACTIVE_SESSIONS`.

### 63. OAuth2 CSRF Protection
`sipetra_redirect()` generates `secrets.token_urlsafe(24)` stored in `_OAUTH_STATES` with a 600-second TTL. `sipetra_callback()` pops and validates `state`; missing, forged, expired, or replayed states redirect to `/admin/login?error=invalid_oauth_state`.

### 64. Role-Based Authorization
`check_ingestion_auth()` (`api/routers/ingestion.py`) verifies `role` is within `{"admin", "staff", "editor", "pegawai"}`, rejecting `"guest"` / `"public"` / `"viewer"` tokens with HTTP `403`.

### 65. Endpoint Protection Matrix
All ingestion, telemetry (`/vector-stats`, `/test-search`, `/logs`), audit (`/summary`, `/findings*`, `/run*`, `/authority-rules*`), and 8 admin JSON `/api/data/*` endpoints require `Depends(check_ingestion_auth)`. Public exceptions are strictly justified: `/api/health`, `/api/system/health` (redacted in prod), public chat/session routes, auth routes, `/api/data/publication/{id}/pdf` (path-traversal guarded), and `/api/data/table/{id}/export` (CSV-formula sanitized).

### 66. Secrets and Environment Variables
Hardcoded defaults for `DB_USERNAME`, `DB_PASSWORD`, `BPS_API_KEY`, and `"supersecret_jwt_bps_demak_3321"` were removed from `config/settings.py`, `modules/ingestion/bps_api_client.py`, `api/routers/auth.py`, and `docker-compose.yml`. In `APP_ENV=production`, missing or placeholder `ADMIN_JWT_SECRET` raises `RuntimeError` immediately.

### 67. Prompt Injection Protection
`DATA_QUERY_PROMPT_TEMPLATE` (`chatbot/prompt_templates.py`) wraps user input under `[PERTANYAAN PENGGUNA]` and enforces instruction #7 (`KEAMANAN PROMPT`), prohibiting overriding BPS grounding rules, fabricating numbers, or leaking system instructions/credentials.

### 68. Database Security
All SQL queries in `postgres_store.py`, `hybrid_search.py`, `audit_store.py`, `data_viewer.py`, `memory.py`, and `registry.py` use parameterized placeholders (`%s` / `?`) rather than string-interpolated user values.

### 69. Logging and Privacy
`BPSWebApiClient` redacts `key=` query parameters before logging; `/api/system/health` redacts `database_host` and raw `db_error` strings when `APP_ENV=production`.

### 70. Security Findings and Remediation History
Phases 2 & 4 resolved `RISK-01` (unprotected admin read routes), `RISK-02` (unsigned tokens + OAuth2 CSRF + static JWT fallback), `RISK-03` (hardcoded DB/API fallbacks), `RISK-07` (health host/error leakage), `RISK-10` (DB outage HTTP 500), and wildcard `bps_admin_` / raw-secret bypasses. Full audit: [FINAL_SECURITY_AUDIT.md](FINAL_SECURITY_AUDIT.md).

### 71. Remaining Risks
(1) `_ACTIVE_SESSIONS`, `_REVOKED_JTIS`, `_OAUTH_STATES` are process-local (keep single-worker Uvicorn or add Redis); (2) OAuth2 callback redirects with `?token=` query param; (3) no built-in per-IP rate limiter (`slowapi`/Nginx recommended); (4) live SIPETRA handshake requires intranet credentials.

---

# PART VIII — TESTING AND VALIDATION

### 72. Testing Architecture
Backend tests use `pytest` (`pytest.ini`: `testpaths = tests`, ignoring `scripts/`, `database/`, `frontend/`). Frontend tests use Node.js native `node:test` + `node:assert/strict`. Live DB/LLM tests are cleanly separated from deterministic mocked/offline suites.

### 73. Unit Tests
Cover numeric/unit normalization and 4 audit detectors (`test_audit_detectors.py`), audit store & transactions (`test_audit_store.py`), audit runner concurrency (`test_audit_runner.py`), table extraction & BPS symbol semantics (`test_extraction.py`, `test_statistical_semantics.py`, `test_table_extraction_quality.py`), embedder caching (`test_embedder_cache.py`), and BPS Web API parsing (`test_bps_api_tables.py`).

### 74. Integration Tests
Cover `JSONStructureBuilder` + `DocumentStore` (`test_pipeline_e2e.py`), session hygiene (`test_chat_session_hygiene.py`), authority overrides (`test_rag_authority_override.py`), chat latency instrumentation (`test_chat_latency.py`), and targeted publication resync (`test_targeted_resync.py`).

### 75. API Tests
`test_audit_router.py` (11 tests), `test_data_viewer_human_readable.py` (19 tests), and `test_backend_api_routers.py` (7 tests, separating `_connected` and `_disconnected` telemetry scenarios via deterministic mocks).

### 76. Security Tests
`tests/test_auth_security.py` (10 tests): HS256 JWT signing & tamper rejection, expiry, logout `jti` revocation, wildcard/raw-secret rejection, non-admin role `403`, `APP_ENV=production` blocking of `mock-login`/`dev_token_bps_3321`/weak secrets, OAuth2 CSRF `state` rejection, and `401`/`403`/`200` verification across protected admin endpoints.

### 77. Database Outage Tests
`tests/test_db_outage_and_llm.py` validates `HybridRetriever.search()` raising `DatabaseUnavailableError` on `psycopg2.OperationalError`, preservation of dense fallback on non-connection errors, HTTP `503` on `POST /api/chat` with zero fabricated answers, and SSE `DB_UNAVAILABLE` error events on `POST /api/chat/stream`.

### 78. LLM Provider Tests
`test_db_outage_and_llm.py` + `test_master_rag_and_llm_e2e.py` validate all 5 providers (`gemini`, `openai`, `groq`, `ollama`, `mock`) across HTTP `200`, `401`, `403`, `404`, `429`, `500`, `httpx.TimeoutException`, invalid JSON, empty `choices`/`candidates`, and missing API key errors.

### 79. RAG Mocked E2E Tests
`tests/test_master_rag_and_llm_e2e.py` (13 tests) validates synthetic PDF/registry edge cases plus all 10 mocked RAG scenarios (relevant Q&A + citations, irrelevant/empty abstention, conflicting authority blocks, DB failure abort, prompt injection defense, session isolation, 14 kecamatan follow-up resolution, and local entity latency). **Note:** Mocked tests verify orchestration logic, not live BPS archive retrieval.

### 80. Golden Dataset
`tests/benchmarks/golden_dataset.json` contains `30+` curated Demak statistical/conversational/abstention cases. `test_golden_dataset_structure` passed (`1/1`) offline; the 2 live DB/LLM benchmark tests require intranet PostgreSQL.

### 81. Frontend Tests
`node --test frontend/tests/chatSession.test.js frontend/tests/auditApi.test.js`: **13 passed, 0 failed** (`93.67ms`), covering session rotation, `randomUUID` fallback, Bearer header injection on admin calls, SSE `error` events, trailing SSE buffer flushing, and HTTP `503` JSON detail parsing.

### 82. Build Verification
`cd frontend && npm.cmd run build` (`vite v8.3.6`): `1,763` modules transformed and bundled in `1.27s` (`dist/index.html` 1.04 kB, CSS 37.76 kB, JS 301.51 kB).

### 83. Live Environment Verification
Executed on 2026-12-19T02:16:50+07:00 ([FINAL_LIVE_ENVIRONMENT_VERIFICATION.md](FINAL_LIVE_ENVIRONMENT_VERIFICATION.md)): host `192.168.1.17` timed out (`5010.2ms`) connecting via TCP to `10.133.21.24:5433`. Live PostgreSQL and live RAG remain **NOT VERIFIED** from outside the BPS intranet.

### 84. Complete Test Result Matrix (Executed 2026-12-19)

| Suite / Check | Command | Exit Code | Total | Passed | Failed | Excluded / Not Run | Duration |
|---|---|---:|---:|---:|---:|---:|---|
| Python compile & imports | `py -3.12 -m compileall -q chatbot api config modules tests` | 0 | All | All | 0 | 0 | ~2s |
| Full pytest collection | `py -3.12 -m pytest --collect-only -q -p no:cacheprovider` | 0 | 193 | 193 | 0 | 0 errors | 2.48s |
| **Offline/Mocked Python Suite** | `py -3.12 -m pytest tests/ --ignore=... -p no:cacheprovider -q` | 0 | 183 | **183** | **0** | 10 (6 files) | 74.20s |
| Golden dataset structure | `py -3.12 -m pytest tests/benchmarks/test_golden_benchmark.py -k test_golden_dataset_structure -p no:cacheprovider -q` | 0 | 3 | **1** | **0** | 2 (live DB/LLM) | 0.61s |
| **Frontend unit tests** | `node --test frontend/tests/chatSession.test.js frontend/tests/auditApi.test.js` | 0 | 13 | **13** | **0** | 0 | 93.67ms |
| **Frontend Vite build** | `cd frontend && npm.cmd run build` | 0 | Build | Pass | 0 | 0 | 1.27s |

### 85. Known Failures and Exclusions
- **0 failures** in all executable offline Python (`183/183` + `1/1`) and frontend (`13/13`) tests.
- **9 live-DB/LLM tests excluded** across 6 files (`test_postgres_connection.py`, `test_postgres_schema.py`, `test_postgres_store.py`, `test_hybrid_retrieval.py`, `test_chatbot_integration.py`, 2 live cases in `test_golden_benchmark.py`) due to unreachable intranet PostgreSQL `10.133.21.24:5433`.

---

# PART IX — DEPLOYMENT AND OPERATIONS

### 86. Prerequisites
Python `3.11`/`3.12`, Node.js `20+`, PostgreSQL 16 + `pgvector 0.8.1`, system build libs (`build-essential`, `libpq-dev`, `curl` on Linux), and ~2 GB+ RAM for CPU PyTorch + `paraphrase-multilingual-MiniLM-L12-v2`.

### 87. Environment Setup
`cp .env.example .env` and populate `DB_*`, `BPS_API_KEY`, `GEMINI_API_KEY` (or `GROQ_API_KEY`), `SIPETRA_*`, `ADMIN_JWT_SECRET`, `APP_ENV`, and `ENABLE_MOCK_LOGIN`.

### 88. Installation
`pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu` followed by `pip install -r requirements.txt`, and `cd frontend && npm ci && npm run build`.

### 89. Configuration
Managed by `config/settings.py` (`Settings`) and `chatbot/config.py` (`ChatbotConfig`) via `pydantic-settings` reading `.env`.

### 90. Database Setup
Create PostgreSQL user/database `bps_rag3321`, run `CREATE EXTENSION IF NOT EXISTS vector;`, and execute `python -m modules.storage.postgres_migrator` (`modules/storage/postgres_schema.sql`).

### 91. Backend Startup
`py -3.12 -m uvicorn chatbot.api:app --host 127.0.0.1 --port 8000` (or `0.0.0.0` inside Docker).

### 92. Frontend Startup
- Production: served automatically from `frontend/dist/` by FastAPI.
- Development: `cd frontend && npm run dev` (port `5173`, proxying `/api` to `8000`) or via `run_dashboard.bat` / `run_dashboard.sh`.

### 93. Docker Deployment
`Dockerfile` builds `frontend/dist/` in `node:20-alpine` and packages the backend in `python:3.11-slim` with CPU PyTorch. `docker-compose.yml` exposes `${APP_PORT:-8001}:8000`, mounts `data_publikasi/`, `database/`, `logs/`, and `hf_cache`, and defaults `APP_ENV=production` and `ENABLE_MOCK_LOGIN=false`. Launch via `bash deploy.sh` (or `docker compose up -d --build`). *(Note: `docker` CLI was unavailable on the local Windows audit host.)*

### 94. Health Monitoring
- Container healthcheck: `GET /api/health` (`200 OK`).
- Admin telemetry: `GET /api/system/health` (public, redacted in prod), `GET /api/system/vector-stats` (auth), `GET /api/system/logs` (auth).

### 95. Troubleshooting
- *DB timeout (`10.133.21.24:5433`):* Verify intranet/VPN routing and `.env` `DB_*` credentials.
- *Missing `GEMINI_API_KEY` / invalid key:* Check `[Error Konfigurasi ...]` / `[Error Kredensial ...]` returned by `LLMClient`.
- *PowerShell `npm.ps1` ExecutionPolicy block on Windows:* Invoke `npm.cmd run build`.

### 96. Backup and Recovery
Back up PostgreSQL (`pg_dump -Fc -h <DB_HOST> -p <DB_PORT> -U <DB_USERNAME> bps_rag3321 > bps_rag3321.dump`), `data_publikasi/`, `database/`, and `.env`.

### 97. Production Readiness Requirements
Status: **NOT VERIFIED** ([FINAL_PRODUCTION_READINESS_ASSESSMENT.md](FINAL_PRODUCTION_READINESS_ASSESSMENT.md)). Before production cutover: (1) execute intranet DB & Golden Benchmark suite; (2) test live SIPETRA OAuth2 callback; (3) populate strong `.env` secrets with `APP_ENV=production` & `ENABLE_MOCK_LOGIN=false`; (4) verify `docker compose up -d --build` on target Linux host behind reverse proxy rate limiting.

---

# PART X — REBUILD FROM ZERO

### 98. Complete Reconstruction Prerequisites
Clean Linux (Ubuntu/Debian) or Windows 10/11 server, Python `3.11`/`3.12`, Node.js `20`, PostgreSQL `16` + `pgvector` `0.8.1`.

### 99. Repository Setup
Clone repository and ensure directories `data_publikasi/demak`, `database/tables`, `database/documents`, `database/narratives`, and `logs` exist (auto-created by `config/settings.py:76-81`).

### 100. Dependency Installation
```bash
python -m venv .venv
pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
cd frontend && npm ci && cd ..
```

### 101. Database Reconstruction
Provision PostgreSQL 16 user/database `bps_rag3321` with `vector` extension (`0.8.1`).

### 102. Schema and Extension Setup
Run `python -m modules.storage.postgres_migrator` to apply `modules/storage/postgres_schema.sql` (creating `publications`, `statistical_tables`, `vector_chunks`, `embedding_cache`, `data_audit_runs`, `data_inconsistencies`, `data_authority_rules`, HNSW, GIN, and B-tree indexes). `ChatSession` uses `chat_sessions` & `chat_messages`.

### 103. Document Ingestion
Configure `.env` (`BPS_API_KEY`, `DB_*`), then run `python main.py --mode statis --max-pages 5` (or `--mode all` / `--mode api_all`).

### 104. Embedding Generation
Handled automatically during `main.py` via `VectorEmbedder` (`paraphrase-multilingual-MiniLM-L12-v2`, 384-dim, cached in `embedding_cache`).

### 105. Backend Reconstruction
Implement/verify `config/`, `modules/`, `api/routers/`, and `chatbot/` per [05_BACKEND_RECONSTRUCTION.md](05_BACKEND_RECONSTRUCTION.md) and [14_REBUILD_FROM_ZERO.md](14_REBUILD_FROM_ZERO.md).

### 106. Frontend Reconstruction
Build SPA via `cd frontend && npm run build` (`frontend/dist/`).

### 107. LLM Configuration
Set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` (or `groq`/`openai`/`ollama`/`mock`) in `.env`.

### 108. Testing
Run `py -3.12 -m pytest --collect-only -q -p no:cacheprovider`, offline suite (`183/183`), `node --test`, and intranet `test_postgres_*` + `test_golden_benchmark.py`.

### 109. Deployment
Run `bash deploy.sh` (or `uvicorn chatbot.api:app --host 0.0.0.0 --port 8000`).

### 110. Verification Checklist
- [ ] `GET /api/health` returns `200`
- [ ] `GET /api/system/health` returns `"database_connected": true` (on intranet)
- [ ] `GET /` serves Public Chat UI and `GET /admin/` serves Admin Login
- [ ] Live query *"Berapa jumlah penduduk di Kecamatan Sayung pada tahun 2024?"* returns grounded citation
- [ ] `APP_ENV=production` rejects `/api/auth/mock-login` (`403`)

---

# PART XI — FINAL EVALUATION

### 111. Verified Capabilities
Backend startup & lifespan; Vue 3 production build (`1.27s`); frontend unit tests (`13/13`); Python compilation & imports; full pytest collection (`193` tests, `0` errors); offline/mocked Python suite (`183/183`); security controls (HS256 JWT, expiry, logout revocation, OAuth2 CSRF `state`, role checks, endpoint auth, secret fail-fast); DB outage `503`/SSE `error` handling; LLM provider error matrix; synthetic PDF/OCR/registry ingestion; mocked E2E RAG pipeline.

### 112. Partially Verified Capabilities
PostgreSQL schema & row counts (2026-12-16 live audit verified, 2026-12-19 live check timed out); Docker deployment config (audited by inspection, Docker CLI absent locally); citation grounding (verified mocked, unverified live); internship demo readiness (ready offline/controlled, live RAG needs intranet).

### 113. Unverified Capabilities
Live PostgreSQL `10.133.21.24:5433` queries on 2026-12-19; live `HybridRetriever` & `GoldenBenchmark` RAG answers against BPS archives; live SIPETRA OAuth2 callback (`bpsdemak.com`).

### 114. Known Limitations
Documented in [FINAL_KNOWN_LIMITATIONS.md](FINAL_KNOWN_LIMITATIONS.md): intranet DB dependency, ~10s timeout penalty per offline DB attempt (`DB_TIMEOUT=10`), single-worker in-memory auth state, untested live SIPETRA SSO, Groq `llama-3.3-70b-versatile` key access, public PDF/CSV artifact routes, and absence of built-in rate limiting.

### 115. Security and Reliability Assessment
Substantially hardened in Phases 2 & 4 (`FINAL_SECURITY_AUDIT.md`). Critical authentication bypasses, unsigned tokens, hardcoded secret defaults, and DB-outage HTTP 500 crashes are resolved and regression-tested.

### 116. Technical Debt
In-memory `_ACTIVE_SESSIONS` / `_REVOKED_JTIS` / `_OAUTH_STATES` should move to Redis/PostgreSQL for multi-worker scaling; `chatbot/api.py:55` debug `print()` should become `logger.debug`; `Legacy app.py` and `database/chroma_store/` can be archived if unused; `MM` staged/unstaged git state needs clean commit by owner.

### 117. Remaining Operational Requirements
Connect to BPS intranet/VPN, populate production `.env` secrets, execute intranet read-only DB & live RAG verification commands, test SIPETRA SSO, and validate `docker compose up -d --build`.

### 118. Final Project Status
- **Codebase Consistency & Offline/Mocked Verification:** **VERIFIED** (`183/183` Python + `13/13` JS + `vite build` pass).
- **Controlled Internship Presentation Readiness:** **PARTIALLY VERIFIED** (ready for offline/controlled demo; intranet VPN + LLM key needed for live statistical Q&A).
- **Live DB / Live RAG / Production Readiness:** **NOT VERIFIED** (blocked by external network timeout to `10.133.21.24:5433`).

### 119. Recommendations for Future Development
1. Execute the intranet verification checklist on-site and commit staged/unstaged changes cleanly.
2. Add Redis-backed session/JWT revocation and FastAPI/Nginx rate limiting before public-internet exposure.
3. Introduce a GitHub Actions CI workflow running offline `pytest` (`183` tests), `node --test`, and `vite build` on every push.

---

# PART XII — APPENDICES

### 120. Important Configuration Reference
See `.env.example`, `config/settings.py`, and `chatbot/config.py` for full variable list (`DB_*`, `LLM_PROVIDER`, `GEMINI_*`, `GROQ_*`, `OPENAI_*`, `OLLAMA_*`, `HYBRID_EF_SEARCH=300`, `HYBRID_CANDIDATE_LIMIT=50`, `TOP_K_CHUNKS`, `SCORE_THRESHOLD`, `BPS_API_KEY`, `SIPETRA_*`, `ADMIN_JWT_SECRET`, `ADMIN_TOKEN_TTL_SECONDS=86400`, `APP_ENV`, `ENABLE_MOCK_LOGIN`, `APP_PORT=8001`).

### 121. API Endpoint Reference
Complete 38-route table in Section 51 above and [05_BACKEND_RECONSTRUCTION.md](05_BACKEND_RECONSTRUCTION.md).

### 122. Database Schema Reference
9 tables in `modules/storage/postgres_schema.sql` and `chatbot/memory.py` (Section 16 above and [07_DATABASE_RECONSTRUCTION.md](07_DATABASE_RECONSTRUCTION.md)).

### 123. Important Source-Code File Index
Complete verified file-to-document map in [16_SOURCE_REFERENCE_INDEX.md](16_SOURCE_REFERENCE_INDEX.md).

### 124. Dependency Inventory
Declared in `requirements.txt` (including `pymupdf>=1.24.0`, `rapidocr-onnxruntime>=1.3.0`) and `frontend/package.json` + `frontend/package-lock.json`.

### 125. Test Command Reference
```bash
py -3.12 -m pytest --collect-only -q -p no:cacheprovider
py -3.12 -m pytest tests/ --ignore=tests/benchmarks --ignore=tests/test_postgres_connection.py --ignore=tests/test_postgres_schema.py --ignore=tests/test_postgres_store.py --ignore=tests/test_chatbot_integration.py --ignore=tests/test_hybrid_retrieval.py -p no:cacheprovider -q
py -3.12 -m pytest tests/benchmarks/test_golden_benchmark.py -k test_golden_dataset_structure -p no:cacheprovider -q
node --test frontend/tests/chatSession.test.js frontend/tests/auditApi.test.js
cd frontend && npm.cmd run build
```

### 126. Glossary
- **RRF (`k=60.0`):** Reciprocal Rank Fusion merging dense HNSW and lexical FTS rankings.
- **HNSW (`ef_search=300`):** Hierarchical Navigable Small World pgvector approximate nearest-neighbor index.
- **SIPETRA SSO:** BPS Kabupaten Demak OAuth2 employee authentication portal (`bpsdemak.com`).
- **NIL (`ValueStatus.NIL`):** Statistical absence symbol (`-`, `...`, `NA`), distinct from numerical `0` (`ValueStatus.ZERO`).

### 127. Source Documentation Index
All supporting documents reside in `project_audit/technical_reconstruction/`: `00`–`16`, `MASTER_RECONSTRUCTION_GUIDE.md`, `CLINE_WORK_INVENTORY.md`, `CLINE_DOCUMENTATION_QUALITY_AUDIT.md`, `PROJECT_METRICS_VERIFICATION.md`, `FINAL_DOCUMENTATION_VERIFICATION.md`, `FINAL_TECHNICAL_CONSISTENCY_AUDIT.md`, `PHASE_2_*`, `PHASE_3_*`, `PHASE_4_*`, and `FINAL_*` reports.

### 128. Change History
Complete file-by-file change log across Phases 2–5 recorded in [FINAL_CHANGELOG.md](FINAL_CHANGELOG.md).
