# Rebuild From Zero Guide — Sahabat Data BPS Demak (RAG3321)

**Purpose:** Step-by-step technical reconstruction guide to rebuild Sahabat Data BPS from an empty environment, referencing actual source files and verified configuration.  
**Execution Distinction:** Commands under `[EXEC]` are directly runnable against the repository; sections marked `[CONCEPTUAL]` describe the architectural/code structure to re-implement if building from scratch without existing source files.

---

## Stage 1: Environment Preparation `[EXEC]`
- **Prerequisites:** Windows 10/11 or Ubuntu/Debian Linux; Python 3.11 or 3.12; Node.js 20+; PostgreSQL 16 with `pgvector` 0.8.1.
- **Commands (Linux/Debian):**
  ```bash
  sudo apt-get update && sudo apt-get install -y build-essential libpq-dev curl tzdata python3.11 python3.11-venv nodejs npm
  ```
- **Verification:** `python --version && node --version && npm --version`

## Stage 2: Dependency Installation `[EXEC]`
- **Files Involved:** `requirements.txt`, `Dockerfile`, `frontend/package.json`.
- **Commands:**
  ```bash
  python -m venv .venv
  # Activate: source .venv/bin/activate (Linux) or .venv\Scripts\activate (Windows)
  pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
  pip install --no-cache-dir -r requirements.txt
  pip install pymupdf rapidocr-onnxruntime reportlab  # Required by extraction/export, omitted in requirements.txt
  cd frontend && npm ci && cd ..
  ```
- **Verification:** `python -c "import fastapi, pdfplumber, fitz, rapidocr_onnxruntime, sentence_transformers, psycopg2, pgvector"`

## Stage 3: Directory Structure `[EXEC / CONCEPTUAL]`
- **Files Involved:** `01_COMPLETE_DIRECTORY_STRUCTURE.md`, `config/settings.py:20-32,76-81`.
- **Structure:**
  ```text
  ├── api/routers/          # audit.py, auth.py, data_viewer.py, ingestion.py, system_telemetry.py
  ├── chatbot/              # api.py, bot.py, config.py, llm_client.py, memory.py, prompt_templates.py, rag_feeder.py, cli.py
  ├── config/               # settings.py, database.py
  ├── modules/
  │   ├── audit/            # detectors.py, runner.py
  │   ├── extraction/       # pdf_pipeline.py, table_extractor.py, table_cleaner.py, text_extractor.py, ocr_handler.py
  │   ├── ingestion/        # bps_api_client.py, bps_table_parser.py, registry.py
  │   ├── retrieval/        # hybrid_search.py, entity_dictionary.py
  │   ├── storage/          # postgres_store.py, audit_store.py, vector_store.py, doc_store.py
  │   ├── structuring/      # json_builder.py
  │   └── vectorization/    # embedder.py
  ├── frontend/             # Vue 3 + Vite + Tailwind SPA
  ├── data_publikasi/demak/ # Downloaded PDFs
  ├── database/             # tables/, documents/, narratives/, bps_registry.db
  ├── logs/                 # Loguru logs
  └── tests/                # 22 pytest files
  ```
- **Verification:** `config/settings.py` auto-creates `DEMAK_DATA_DIR`, `LOGS_DIR`, `DATABASE_DIR`, `DOCUMENTS_DIR`, `TABLES_DIR`, `NARRATIVES_DIR` on import.

## Stage 4: Environment Variables `[EXEC]`
- **Files Involved:** `.env.example`, `config/settings.py`, `chatbot/config.py`.
- **Commands:**
  ```bash
  cp .env.example .env
  ```
- **Configuration:** Set `DB_HOST`, `DB_PORT`, `DB_DATABASE`, `DB_USERNAME`, `DB_PASSWORD`, `LLM_PROVIDER=gemini`, `GEMINI_API_KEY`, `SIPETRA_CLIENT_ID`, `SIPETRA_CLIENT_SECRET`, and a strong `ADMIN_JWT_SECRET`.
- **Verification:** `python -c "from config.settings import settings; print(settings.DB_HOST, settings.DB_PORT)"`

## Stage 5: Database Creation & Schema `[EXEC / CONCEPTUAL]`
- **Files Involved:** `config/database.py`, `modules/storage/postgres_store.py`, `modules/storage/audit_store.py`, `07_DATABASE_RECONSTRUCTION.md`.
- **Commands (PostgreSQL):**
  ```sql
  CREATE USER bpsdemak WITH PASSWORD '<strong_password>';
  CREATE DATABASE bps_rag3321 OWNER bpsdemak;
  \c bps_rag3321
  CREATE EXTENSION IF NOT EXISTS vector;
  ```
- **Tables (9 total):** `publications`, `statistical_tables`, `vector_chunks` (`VECTOR(384)`, `TSVECTOR`, HNSW + GIN indexes), `embedding_cache`, `chat_sessions`, `chat_messages`, `data_audit_runs`, `data_inconsistencies`, `data_authority_rules`.
- **Verification:** `python -m pytest tests/test_postgres_connection.py tests/test_postgres_schema.py -p no:cacheprovider`

## Stage 6: Backend Implementation `[CONCEPTUAL]`
- **Files Involved:** `chatbot/api.py`, `api/routers/{audit,auth,data_viewer,ingestion,system_telemetry}.py`, `05_BACKEND_RECONSTRUCTION.md`.
- **Implementation:** FastAPI app with CORS middleware, lifespan initialization, 6 core routes in `chatbot/api.py`, 5 modular routers (32 routes), and static SPA fallback (`/{full_path:path}`) serving `frontend/dist/`.

## Stage 7: Authentication Implementation `[CONCEPTUAL]`
- **Files Involved:** `api/routers/auth.py`, `11_AUTHENTICATION_AND_SECURITY.md`.
- **Implementation:** SIPETRA OAuth2 (`/api/auth/sipetra/redirect`, `/callback`), `/api/auth/mock-login` (dev only — should be guarded by environment flag in production), `/api/auth/me`, `/api/auth/logout`, and Bearer token dependency for `/api/ingestion/*` and `/api/audit/*` mutations. **Hardening:** Replace unsigned `bps_{user}_{ts}` strings with signed JWTs using `ADMIN_JWT_SECRET` and validate OAuth2 `state`.

## Stage 8: Frontend Implementation `[CONCEPTUAL / EXEC]`
- **Files Involved:** `frontend/src/{main.js,App.vue,router.js}`, `frontend/src/lib/{api.js,chatSession.js}`, `frontend/src/views/`, `06_FRONTEND_RECONSTRUCTION.md`.
- **Build Command:** `cd frontend && npm run build` (outputs to `frontend/dist/`).

## Stage 9: Document Ingestion `[CONCEPTUAL]`
- **Files Involved:** `main.py`, `run_ingestion.py`, `modules/ingestion/{bps_api_client.py,bps_table_parser.py,registry.py}`, `08_DOCUMENT_INGESTION_RECONSTRUCTION.md`.
- **Implementation:** Scrape `demakkab.bps.go.id/id/publication` and query `webapi.bps.go.id/v1/api/` (`domain=3321`), tracking SHA-256 checksums and status in `publications` and `bps_registry.db`.

## Stage 10: PDF & Table Extraction `[CONCEPTUAL]`
- **Files Involved:** `modules/extraction/{pdf_pipeline.py,table_extractor.py,table_cleaner.py}`.
- **Implementation:** Extract multi-page tables via `pdfplumber`, preserve BPS statistical symbols (`-`, `0`, `NA`), strip watermarks, flatten multi-level headers (`HEADER_MAX_SCAN_ROWS=4`), and normalize Indonesian/English decimals.

## Stage 11: OCR Processing `[CONCEPTUAL]`
- **Files Involved:** `modules/extraction/{ocr_handler.py,text_extractor.py}`.
- **Implementation:** Detect scanned/image-only PDF pages via PyMuPDF (`fitz`) and run `rapidocr_onnxruntime` fallback to extract text.

## Stage 12: Chunking `[CONCEPTUAL]`
- **Files Involved:** `modules/structuring/json_builder.py`, `config/settings.py:64-65`.
- **Implementation:** Convert cleaned tables into structured JSON (`database/tables/<table_id>.json`) and row-to-text narrative chunks (`CHUNK_SIZE=500`, `CHUNK_OVERLAP=50`) with metadata (`daerah`, `tahun`, `kategori`, `judul_tabel`, `satuan`, `sumber`).

## Stage 13: Embedding Generation `[CONCEPTUAL]`
- **Files Involved:** `modules/vectorization/embedder.py`.
- **Implementation:** Load `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384 dimensions) thread-safely; compute MD5 content hash and check `embedding_cache` before encoding.

## Stage 14: Vector Storage `[CONCEPTUAL]`
- **Files Involved:** `modules/storage/postgres_store.py`.
- **Implementation:** Upsert `vector_chunks` with `VECTOR(384)` embedding and HNSW index.

## Stage 15: Full-Text Search `[CONCEPTUAL]`
- **Files Involved:** `modules/storage/postgres_store.py`, `modules/retrieval/hybrid_search.py`.
- **Implementation:** Populate `tsv` (`TSVECTOR`) column with GIN index for PostgreSQL lexical ranking (`ts_rank_cd`).

## Stage 16: Hybrid Retrieval `[CONCEPTUAL]`
- **Files Involved:** `modules/retrieval/{hybrid_search.py,entity_dictionary.py}`, `09_RAG_PIPELINE_RECONSTRUCTION.md`.
- **Implementation:** `DemakEntityExtractor` parses 14 Demak kecamatan and year; `HybridRetriever` executes `SET LOCAL hnsw.ef_search = 300`, combines dense HNSW rank and lexical FTS rank using RRF (`1.0 / (60.0 + rank)`).

## Stage 17: RAG Orchestration `[CONCEPTUAL]`
- **Files Involved:** `chatbot/{rag_feeder.py,bot.py}`.
- **Note:** Before running existing `chatbot/rag_feeder.py`, resolve the git merge conflict at lines 947–954.
- **Implementation:** `RAGFeeder` fetches top-K chunks (`TOP_K_CHUNKS=4`), loads table previews from `database/tables/`, resolves publication links, injects authority overrides, and formats grounded context.

## Stage 18: LLM Integration `[CONCEPTUAL]`
- **Files Involved:** `chatbot/{llm_client.py,prompt_templates.py,config.py}`, `10_LLM_AND_PROMPT_ENGINEERING.md`.
- **Implementation:** `LLMClient` dispatches across Gemini (with SSE streaming and 429/404 cooldowns), OpenAI, Groq, Ollama, or Mock using `BPS_SYSTEM_PROMPT` and `DATA_QUERY_PROMPT_TEMPLATE`.

## Stage 19: Conversation Management `[CONCEPTUAL]`
- **Files Involved:** `chatbot/memory.py`, `frontend/src/lib/chatSession.js`.
- **Implementation:** Persist sessions/messages in `chat_sessions` & `chat_messages`; frontend generates `pub_` session IDs in `localStorage` and supports `DELETE /api/session/{session_id}`.

## Stage 20: Frontend/Backend Integration `[EXEC]`
- **Files Involved:** `frontend/vite.config.js`, `frontend/src/lib/api.js`, `chatbot/api.py`.
- **Commands:** Run `run_dashboard.bat` (Windows) or `bash run_dashboard.sh` (Linux) for dev, or `docker compose up -d --build` for unified production serving on port `8001`.

## Stage 21: Testing `[EXEC]`
- **Commands:**
  ```bash
  node --test frontend/tests/chatSession.test.js frontend/tests/auditApi.test.js
  python -m pytest tests/ --ignore=tests/benchmarks -p no:cacheprovider -q
  ```
- **Verification:** Confirm 11/11 JS tests pass and Python unit/integration tests pass without collection errors.

## Stage 22: Deployment `[EXEC]`
- **Commands:** `bash deploy.sh` (copies `.env.example` if missing, builds multi-stage Docker image, starts `rag3321-web` container).
- **Verification:** `curl -f http://localhost:8001/api/health`

## Stage 23: Initial Data Ingestion `[EXEC]`
- **Commands:**
  ```bash
  python main.py --mode all --limit 10   # Smoke test 10 publications
  python main.py --mode all              # Full ingestion (478+ publications)
  python main.py --mode api_tables       # BPS Web API dynamic/static tables
  ```
- **Verification:** Query `SELECT COUNT(*) FROM publications; SELECT COUNT(*) FROM vector_chunks;`

## Stage 24: Final Verification `[EXEC]`
- **Checks:**
  1. `GET http://localhost:8001/api/health` returns `200 OK`.
  2. `GET http://localhost:8001/` loads Public Chatbot UI; test a Demak statistical query (e.g., *"Jumlah penduduk Kecamatan Demak tahun 2024"*).
  3. `GET http://localhost:8001/admin/` loads Admin Command Center (`DataExplorerView`, `IngestionHubView`).
  4. `GET http://localhost:8001/api/system/vector-stats` reports populated tables and chunks.
