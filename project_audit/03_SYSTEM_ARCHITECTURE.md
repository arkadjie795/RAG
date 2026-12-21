# System Architecture

## Overall Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         RAG3321 - Sahabat Data BPS Demak                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐    ┌──────────┐  │
│  │   BPS Web    │    │   Ingestion  │    │  Extraction  │    │ Storage  │  │
│  │   API        │───▶│   Pipeline   │───▶│   & OCR      │───▶│  Layer   │  │
│  │ (webapi.bps) │    │ (main.py)    │    │ (pdfplumber, │    │          │  │
│  └──────────────┘    └──────────────┘    │  RapidOCR)   │    │ ┌──────┐ │  │
│                                          └──────────────┘    │ │ PG   │ │  │
│                                                           ┌──▶│ │Vector│ │  │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐  │  │ │Store │ │  │
│  │   Frontend   │◀───│   FastAPI    │◀───│  Retrieval   │──┘  │ └──────┘ │  │
│  │   (Vue 3)    │    │   Backend    │    │  (Hybrid)    │     │ ┌──────┐ │  │
│  │              │    │  (chatbot/)  │    │              │     │ │Chroma│ │  │
│  │ Public +     │    │              │    │ Dense + FTS  │     │ │fallback     │  │
│  │ Admin Portal │    │ LLM Gateway  │    │   + RRF      │     │ └──────┘ │  │
│  └──────────────┘    │ (llm_client) │    └──────────────┘     │ ┌──────┐ │  │
│                      └──────────────┘                         │ │SQLite│ │  │
│                                                                │ │fallback     │  │
│                                                                │ └──────┘ │  │
│                                                                └──────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Component Relationships

### 1. Data Ingestion Flow
```
BPS Web API (Domain 3321)
    │
    ▼
BPSWebApiClient.fetch_publication_page() → PublicationRegistry (SQLite)
    │
    ▼
BPSWebApiClient.download_publication_pdf() → data_publikasi/demak/YYYY/MM/
    │
    ▼
BPSPipelineOrchestrator.run_mode_statis/all/test()
    │
    ├─── PDFExtractionPipeline.process_pdf()
    │       ├─── BPSTableExtractor.extract_tables_from_pdf()  (pdfplumber)
    │       ├─── BPSTextExtractor.extract_text_chunks_from_pdf()
    │       └─── BPSOCRHandler (fallback for flattened PDFs)
    │
    ├─── JSONStructureBuilder.build_rag_chunks_from_extraction()
    │       ├─── structure_table_chunks() → row-level RAG chunks
    │       └─── structure_narrative_chunks() → paragraph chunks
    │
    ├─── VectorEmbedder.embed_rag_chunks() → 384-dim embeddings
    │       ├─── Memory cache (Dict)
    │       └─── PostgreSQL embedding_cache (MD5 content-addressed)
    │
    ├─── DocumentStore.save_document() → Local JSON (tables/, documents/, narratives/)
    │
    ├─── PostgresVectorStore.upsert_chunks() → vector_chunks (HNSW + FTS)
    │
    └─── PostgreSQL statistical_tables (JSONB kolom/records) + publications
```

### 2. Query/Retrieval Flow
```
User Query (Public Chat /admin)
    │
    ▼
BPSChatbot.ask() / stream_ask()
    │
    ├─── is_conversational_or_greeting() → Fast conversational path
    │
    └─── RAG Data Path:
            │
            ▼
        RAGFeeder.feed_context(query, daerah, tahun, kategori, top_k)
            │
            ├─── HybridRetriever.search()  (PostgreSQL)
            │       ├─── Dense: pgvector HNSW cosine (ef_search=300, candidate_limit=50)
            │       ├─── Lexical: FTS tsvector @@ to_tsquery("indonesian", ...)
            │       └─── RRF fusion (k=60) → top-K results
            │
            ├─── _resolve_publication_links() → batch IN queries (max 2)
            ├─── _load_table_previews_batch() → batch IN query for table previews
            ├─── _load_granular_table_preview() → disk JSON first, then PG
            └─── format_rag_context() → structured context for LLM
            │
            ▼
        LLMClient.generate() / stream_generate() (Gemini primary, fallbacks)
            │
            ▼
        SessionManager → ChatSession (PostgreSQL persistence with citations)
```

### 3. Dual-Portal Frontend Architecture
```
┌─────────────────────────────────────────────────────────────┐
│                    FastAPI (chatbot/api.py)                 │
│  ┌─────────────────────┐  ┌─────────────────────────────┐  │
│  │   API Routes        │  │   SPA Static File Serving   │  │
│  │  /api/chat          │  │  /assets/* → frontend/dist  │  │
│  │  /api/chat/stream   │  │  /* → index.html (fallback) │  │
│  │  /api/auth/*        │  └─────────────────────────────┘  │
│  │  /api/ingestion/*   │                                   │
│  │  /api/data/*        │  ┌─────────────────────────────┐  │
│  │  /api/system/*      │  │   Vue 3 SPA (Vite + Tailwind) │  │
│  └─────────────────────┘  │  /            → PublicChatView │  │
│                           │  /chat        → PublicChatView │  │
│                           │  /admin/*     → Admin Views     │  │
│                           │  /admin/ingestion → IngestionHub │  │
│                           │  /admin/data    → DataExplorer  │  │
│                           │  /admin/vector  → VectorObs     │  │
│                           │  /admin/logs    → SystemLogs    │  │
│                           └─────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## Data Flow Diagram (Mermaid)

```mermaid
flowchart TD
    subgraph INGEST["1. Ingestion & Extraction"]
        BPS_API[("BPS Web API\nwebapi.bps.go.id\nDomain 3321")]
        REGISTRY[(SQLite Registry\nbps_registry.db)]
        PDF_STORAGE[("Local PDF Storage\ndata_publikasi/demak/")]
        EXTRACTOR["PDF Extraction Pipeline\n(pdfplumber + OCR fallback)"]
        STRUCTURER["JSON Structure Builder\nRow-to-Text Synthesis"]
        EMBEDDER["Vector Embedder\nSentenceTransformer + PG Cache"]
    end

    subgraph STORAGE["2. Storage Layer"]
        PG_VECTOR[(PostgreSQL + pgvector\nvector_chunks HNSW + FTS)]
        PG_TABLES[(PostgreSQL\nstatistical_tables JSONB)]
        PG_PUBS[(PostgreSQL\npublications)]
        LOCAL_JSON[("Local JSON Files\ntables/, documents/, narratives/")]
        CHROMA[(ChromaDB Fallback)]
        SQLITE_VEC[(SQLite Vector Fallback)]
    end

    subgraph RETRIEVAL["3. Retrieval & RAG"]
        HYBRID["HybridRetriever\nDense + Lexical + RRF"]
        FEEDER["RAGFeeder\nBatch Previews + Link Resolution"]
        LLM["LLMClient\nGemini / OpenAI / Groq / Ollama"]
    end

    subgraph FRONTEND["4. Dual-Portal Frontend"]
        PUBLIC["Public Portal\n/chat - Streaming Chat"]
        ADMIN["Admin Portal\n/ingestion, /data, /vector, /logs"]
    end

    BPS_API --> REGISTRY
    BPS_API --> PDF_STORAGE
    PDF_STORAGE --> EXTRACTOR
    EXTRACTOR --> STRUCTURER
    STRUCTURER --> EMBEDDER
    EMBEDDER --> PG_VECTOR
    EMBEDDER --> PG_TABLES
    EMBEDDER --> LOCAL_JSON
    EMBEDDER -.-> CHROMA
    EMBEDDER -.-> SQLITE_VEC

    PG_VECTOR --> HYBRID
    PG_TABLES --> HYBRID
    HYBRID --> FEEDER
    FEEDER --> LLM
    LLM --> PUBLIC
    LLM --> ADMIN

    REGISTRY -.-> ADMIN
    PG_PUBS -.-> ADMIN
    PG_TABLES -.-> ADMIN
```

## Application Execution Flow

### Startup (Docker)
```bash
docker compose up -d --build
# 1. Node 20 Alpine builds Vue 3 frontend → /app/frontend/dist
# 2. Python 3.11-slim installs torch (CPU) + requirements
# 3. Copies frontend/dist → /app/frontend/dist
# 4. uvicorn chatbot.api:app --host 0.0.0.0 --port 8000
# 5. Lifespan warmup: background thread loads SentenceTransformer
```

### Startup (Development)
```bash
# Windows
.\run_dashboard.bat
# 1. Starts uvicorn (backend :8000) in background
# 2. Starts vite dev server (frontend :5173)
# 3. Opens browser to http://localhost:5173
```

### Request Lifecycle (Public Chat)
1. **Browser** → `POST /api/chat/stream` (SSE)
2. **FastAPI** → `chatbot.api:api_chat_stream` → `BPSChatbot.stream_ask()`
3. **Intent Check** → `is_conversational_or_greeting()` 
   - If true: `LLMClient.stream_generate()` with conversational prompt
   - If false: `RAGFeeder.feed_context()` → `HybridRetriever.search()`
4. **Retrieval** → PostgreSQL HNSW + FTS → RRF → top-K chunks
5. **Enrichment** → Batch table previews + link resolution
6. **Context Format** → `format_rag_context()` → Markdown tables + citations
7. **LLM Generation** → `LLMClient.stream_generate()` → token stream
8. **Persistence** → `ChatSession.add_assistant_message(citations=...)`
9. **Response** → SSE events: `status` → `metadata` → `token*` → `done`

### Background Job (Ingestion)
1. **Admin UI** → `POST /api/ingestion/run` with `{mode, max_pages}`
2. **FastAPI** → `IngestionJobState.reset()` → background thread `_run_crawler_task()`
3. **Orchestrator** → `BPSPipelineOrchestrator.run_mode_statis/all/api_*/test()`
4. **Progress** → `progress_callback(phase, pct, processed, total, log_msg)`
5. **UI Polling** → `GET /api/ingestion/status` every 2.5s → live progress bar
6. **Stop** → `POST /api/ingestion/stop` → `cancel_requested = True`

## Asynchronous Operations

| Operation | Mechanism | Concurrency |
|-----------|-----------|-------------|
| SSE Streaming | `StreamingResponse` + `httpx` async | Per-request generator |
| Ingestion Jobs | `threading.Thread` (daemon) | Single job at a time (global lock) |
| Embedding Warmup | `threading.Thread` at startup | Background, non-blocking |
| LLM Calls | `httpx.Client` (sync) in thread pool | FastAPI handles via threadpool |
| DB Connections | `psycopg2` sync + context managers | Per-request, connection pooling via `get_db_cursor` |

## External Integrations

| Service | Protocol | Purpose | Config |
|---------|----------|---------|--------|
| BPS Web API | HTTPS REST + API Key | Publication catalog, static/dynamic tables | `BPS_API_KEY`, `BPS_API_BASE_URL`, `BPS_DOMAIN_ID=3321` |
| SIPETRA SSO | OAuth2 (RFC 6749) | Admin authentication | `SIPETRA_CLIENT_ID`, `SIPETRA_CLIENT_SECRET`, `SIPETRA_BASE_URL=https://bpsdemak.com` |
| Google Gemini | HTTPS REST (Generative Language API) | Primary LLM | `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.1-flash-lite` |
| OpenAI | HTTPS REST | Fallback LLM | `OPENAI_API_KEY`, `OPENAI_MODEL=gpt-4o-mini` |
| Groq | HTTPS REST (OpenAI-compatible) | Fallback LLM | `GROQ_API_KEY`, `GROQ_MODEL=llama-3.3-70b-versatile` |
| Ollama | HTTP localhost:11434 | Local LLM fallback | `OLLAMA_BASE_URL=http://localhost:11434` |
| HuggingFace Hub | HTTPS | Model download (SentenceTransformer) | `HF_HOME` via Docker volume `hf_cache` |

## Authentication & Authorization Flow

```
Public Chat (no auth)
    │
    ├─── POST /api/chat/stream → BPSChatbot.stream_ask()
    │       └─── Session ID from frontend (per-browser localStorage)
    │
Admin Portal
    │
    ├─── Mock Login: POST /api/auth/mock-login → JWT token in localStorage
    │
    ├─── SIPETRA SSO:
    │       GET /api/auth/sipetra/redirect → bpsdemak.com/oauth/authorize
    │       GET /api/auth/sipetra/callback → code exchange → /api/auth/logout
    │
    ├─── Protected Routes (require Authorization: Bearer <token>):
    │       /api/ingestion/* → check_ingestion_auth()
    │       /api/data/* (admin endpoints) → token validation
    │
    └─── Token Store: In-memory `_ACTIVE_SESSIONS` (dev) → JWT secret from env
```

## Scalability & Performance Considerations

| Layer | Current Approach | Bottleneck | Mitigation |
|-------|------------------|------------|------------|
| Vector Search | pgvector HNSW (ef_search=300) | Cold-start model load | Lifespan warmup + HF cache volume |
| Lexical Search | FTS tsvector + GIN | Generic token filtering | Stopword/ubiquitous token removal |
| Table Previews | Batched `IN` queries (1-2 SQL) | N+1 eliminated | `_load_table_previews_batch()` |
| Link Resolution | Batched `IN` by id + title | N+1 eliminated | `_resolve_publication_links()` |
| PDF Extraction | Sequential (single-thread) | 480 PDFs × 6-12 min | `ProcessPoolExecutor` (planned Phase 1) |
| Embedding Gen | SentenceTransformer batch=32 | GPU unavailable | CPU-only torch + ONNX (planned) |
| Embedding Cache | PostgreSQL `embedding_cache` | Cache hit rate | MD5 content addressing (228k entries) |
