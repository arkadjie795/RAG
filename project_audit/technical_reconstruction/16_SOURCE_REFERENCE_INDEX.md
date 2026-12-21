# Source Reference Index

**Last Verified:** 2026-12-19  
**Workspace Root:** `c:\Users\arkadjie\Documents\Documents\MAGANG BOSSS\IT\RAG`  
**Rule:** Every file path below was verified on disk on 2026-12-19. Relative paths are from the workspace root.

---

## 1. Backend & API (`chatbot/`, `api/`)

| Source Path | Role / Responsibility | Primary Reconstruction Doc |
|---|---|---|
| `chatbot/__init__.py` | Package exports (`RAGFeeder`, `BPSChatbot`) | [05_BACKEND_RECONSTRUCTION.md](05_BACKEND_RECONSTRUCTION.md) |
| `chatbot/api.py` | FastAPI app, lifespan, `/api/chat`, `/api/chat/stream`, `/api/session/{id}`, `/api/health`, SPA fallback | [05_BACKEND_RECONSTRUCTION.md](05_BACKEND_RECONSTRUCTION.md) |
| `chatbot/bot.py` | `BPSChatbot` orchestrator (`ask`, `stream_ask`, follow-up resolution) | [09_RAG_PIPELINE_RECONSTRUCTION.md](09_RAG_PIPELINE_RECONSTRUCTION.md) |
| `chatbot/cli.py` | Interactive CLI chatbot runner | [05_BACKEND_RECONSTRUCTION.md](05_BACKEND_RECONSTRUCTION.md) |
| `chatbot/config.py` | LLM & RAG parameters (`HYBRID_EF_SEARCH=300`, providers) | [10_LLM_AND_PROMPT_ENGINEERING.md](10_LLM_AND_PROMPT_ENGINEERING.md) |
| `chatbot/llm_client.py` | `LLMClient` (Gemini SSE, OpenAI, Groq, Ollama, Mock, cooldowns) | [10_LLM_AND_PROMPT_ENGINEERING.md](10_LLM_AND_PROMPT_ENGINEERING.md) |
| `chatbot/memory.py` | `SessionManager`, `ChatSession` (PostgreSQL `chat_sessions` / `chat_messages`) | [05_BACKEND_RECONSTRUCTION.md](05_BACKEND_RECONSTRUCTION.md) |
| `chatbot/prompt_templates.py` | `BPS_SYSTEM_PROMPT`, `DATA_QUERY_PROMPT_TEMPLATE`, `format_rag_context()` | [10_LLM_AND_PROMPT_ENGINEERING.md](10_LLM_AND_PROMPT_ENGINEERING.md) |
| `chatbot/rag_feeder.py` | `RAGFeeder` (context enrichment, table previews, authority overrides; *git conflict at L947*) | [09_RAG_PIPELINE_RECONSTRUCTION.md](09_RAG_PIPELINE_RECONSTRUCTION.md) |
| `api/routers/audit.py` | `/api/audit/*` (8 routes: summary, findings, run, run-status, authority-rules) | [05_BACKEND_RECONSTRUCTION.md](05_BACKEND_RECONSTRUCTION.md) |
| `api/routers/auth.py` | `/api/auth/*` (6 routes: SIPETRA OAuth2, `mock-login`, `me`, `logout`) | [11_AUTHENTICATION_AND_SECURITY.md](11_AUTHENTICATION_AND_SECURITY.md) |
| `api/routers/data_viewer.py` | `/api/data/*` (10 routes: publications, tables, verify, PDF, export, cross-check) | [05_BACKEND_RECONSTRUCTION.md](05_BACKEND_RECONSTRUCTION.md) |
| `api/routers/ingestion.py` | `/api/ingestion/*` (4 routes: status, run, stop, resync) | [08_DOCUMENT_INGESTION_RECONSTRUCTION.md](08_DOCUMENT_INGESTION_RECONSTRUCTION.md) |
| `api/routers/system_telemetry.py` | `/api/system/*` (4 routes: health, vector-stats, test-search, logs) | [05_BACKEND_RECONSTRUCTION.md](05_BACKEND_RECONSTRUCTION.md) |

---

## 2. Configuration & Database (`config/`, `modules/storage/`)

| Source Path | Role / Responsibility | Primary Reconstruction Doc |
|---|---|---|
| `config/__init__.py` | Package init | [03_TECHNOLOGY_AND_DEPENDENCY_MAP.md](03_TECHNOLOGY_AND_DEPENDENCY_MAP.md) |
| `config/settings.py` | Pydantic `Settings` (DB, paths, BPS API, extraction, embedding) | [13_DEPLOYMENT_AND_OPERATIONS.md](13_DEPLOYMENT_AND_OPERATIONS.md) |
| `config/database.py` | `get_db_connection()`, `get_db_cursor()`, `verify_pgvector_installed()` | [07_DATABASE_RECONSTRUCTION.md](07_DATABASE_RECONSTRUCTION.md) |
| `modules/storage/postgres_schema.sql` | PostgreSQL + pgvector DDL | [07_DATABASE_RECONSTRUCTION.md](07_DATABASE_RECONSTRUCTION.md) |
| `modules/storage/postgres_migrator.py` | Schema migration helper | [07_DATABASE_RECONSTRUCTION.md](07_DATABASE_RECONSTRUCTION.md) |
| `modules/storage/postgres_store.py` | PostgreSQL CRUD for publications, tables, vector chunks | [07_DATABASE_RECONSTRUCTION.md](07_DATABASE_RECONSTRUCTION.md) |
| `modules/storage/doc_store.py` | Local JSON document/table store (`database/tables/`) | [08_DOCUMENT_INGESTION_RECONSTRUCTION.md](08_DOCUMENT_INGESTION_RECONSTRUCTION.md) |
| `modules/storage/vector_store.py` | Vector store abstraction / legacy ChromaDB fallback | [07_DATABASE_RECONSTRUCTION.md](07_DATABASE_RECONSTRUCTION.md) |

---

## 3. Document Processing, OCR, RAG & Audit (`modules/`)

| Source Path | Role / Responsibility | Primary Reconstruction Doc |
|---|---|---|
| `modules/ingestion/bps_scraper.py` | `BPSPublicationScraper` (`demakkab.bps.go.id`) | [08_DOCUMENT_INGESTION_RECONSTRUCTION.md](08_DOCUMENT_INGESTION_RECONSTRUCTION.md) |
| `modules/ingestion/bps_api_client.py` | `BPSApiClient` (`webapi.bps.go.id`, domain `3321`) | [08_DOCUMENT_INGESTION_RECONSTRUCTION.md](08_DOCUMENT_INGESTION_RECONSTRUCTION.md) |
| `modules/ingestion/bps_table_parser.py` | `BPSTableApiParser` (dynamic & static HTML tables) | [08_DOCUMENT_INGESTION_RECONSTRUCTION.md](08_DOCUMENT_INGESTION_RECONSTRUCTION.md) |
| `modules/ingestion/registry.py` | SQLite/PostgreSQL publication registry | [08_DOCUMENT_INGESTION_RECONSTRUCTION.md](08_DOCUMENT_INGESTION_RECONSTRUCTION.md) |
| `modules/extraction/pdf_pipeline.py` | End-to-end PDF extraction orchestrator | [08_DOCUMENT_INGESTION_RECONSTRUCTION.md](08_DOCUMENT_INGESTION_RECONSTRUCTION.md) |
| `modules/extraction/table_extractor.py` | `BPSTableExtractor` (`pdfplumber`) | [08_DOCUMENT_INGESTION_RECONSTRUCTION.md](08_DOCUMENT_INGESTION_RECONSTRUCTION.md) |
| `modules/extraction/table_cleaner.py` | `TableCleaner`, `ValueStatus` (BPS symbols, headers, numbers) | [08_DOCUMENT_INGESTION_RECONSTRUCTION.md](08_DOCUMENT_INGESTION_RECONSTRUCTION.md) |
| `modules/extraction/text_extractor.py` | Narrative text extraction (`PyMuPDF` / `pypdf`) | [08_DOCUMENT_INGESTION_RECONSTRUCTION.md](08_DOCUMENT_INGESTION_RECONSTRUCTION.md) |
| `modules/extraction/ocr_handler.py` | `RapidOCR` (`rapidocr_onnxruntime`) fallback for scanned pages | [08_DOCUMENT_INGESTION_RECONSTRUCTION.md](08_DOCUMENT_INGESTION_RECONSTRUCTION.md) |
| `modules/structuring/json_builder.py` | Row-to-text synthesis & table JSON structuring | [08_DOCUMENT_INGESTION_RECONSTRUCTION.md](08_DOCUMENT_INGESTION_RECONSTRUCTION.md) |
| `modules/vectorization/embedder.py` | 384-dim `paraphrase-multilingual-MiniLM-L12-v2` + MD5 cache | [09_RAG_PIPELINE_RECONSTRUCTION.md](09_RAG_PIPELINE_RECONSTRUCTION.md) |
| `modules/retrieval/entity_dictionary.py` | `DemakEntityExtractor` (14 Demak kecamatan, year, topics) | [09_RAG_PIPELINE_RECONSTRUCTION.md](09_RAG_PIPELINE_RECONSTRUCTION.md) |
| `modules/retrieval/hybrid_search.py` | `HybridRetriever` (HNSW `ef_search=300` + FTS + RRF `k=60`) | [09_RAG_PIPELINE_RECONSTRUCTION.md](09_RAG_PIPELINE_RECONSTRUCTION.md) |
| `modules/audit/audit_store.py` | Audit schema DDL, runs, findings & authority rules CRUD | [07_DATABASE_RECONSTRUCTION.md](07_DATABASE_RECONSTRUCTION.md) |
| `modules/audit/detectors.py` | 4 consistency & chat blind-spot detectors | [05_BACKEND_RECONSTRUCTION.md](05_BACKEND_RECONSTRUCTION.md) |
| `modules/audit/normalizer.py` | Indonesian/English numeric, unit, indicator normalization | [05_BACKEND_RECONSTRUCTION.md](05_BACKEND_RECONSTRUCTION.md) |
| `modules/audit/runner.py` | Background audit job runner & concurrency guard | [05_BACKEND_RECONSTRUCTION.md](05_BACKEND_RECONSTRUCTION.md) |

---

## 4. Frontend (`frontend/src/`, `frontend/`)

| Source Path | Role / Responsibility | Primary Reconstruction Doc |
|---|---|---|
| `frontend/package.json`, `frontend/vite.config.js` | Vue 3, Vite 8, Tailwind 3 build & proxy config | [06_FRONTEND_RECONSTRUCTION.md](06_FRONTEND_RECONSTRUCTION.md) |
| `frontend/src/main.js`, `App.vue`, `router.js`, `style.css` | App bootstrap, root component, routes (`/`, `/admin/*`) | [06_FRONTEND_RECONSTRUCTION.md](06_FRONTEND_RECONSTRUCTION.md) |
| `frontend/src/lib/api.js`, `auditDisplay.js`, `chatSession.js` | API client, audit formatters, `localStorage` session helper | [06_FRONTEND_RECONSTRUCTION.md](06_FRONTEND_RECONSTRUCTION.md) |
| `frontend/src/layouts/PublicLayout.vue`, `AdminLayout.vue` | Public & Admin shell layouts | [06_FRONTEND_RECONSTRUCTION.md](06_FRONTEND_RECONSTRUCTION.md) |
| `frontend/src/views/public/PublicChatView.vue` | Public AI Chatbot UI (SSE streaming, citations) | [06_FRONTEND_RECONSTRUCTION.md](06_FRONTEND_RECONSTRUCTION.md) |
| `frontend/src/views/admin/AdminLoginView.vue` | SIPETRA SSO & dev mock login UI | [06_FRONTEND_RECONSTRUCTION.md](06_FRONTEND_RECONSTRUCTION.md) |
| `frontend/src/views/admin/IngestionHubView.vue` | Ingestion pipeline trigger & status dashboard | [06_FRONTEND_RECONSTRUCTION.md](06_FRONTEND_RECONSTRUCTION.md) |
| `frontend/src/views/admin/DataExplorerView.vue` | Publications, tables & BPS API explorer (+ 8 subcomponents in `components/admin/data-explorer/`) | [06_FRONTEND_RECONSTRUCTION.md](06_FRONTEND_RECONSTRUCTION.md) |
| `frontend/src/views/admin/DataAuditView.vue` | Data consistency audit UI (+ `components/admin/audit/AuditFindingDrawer.vue`) | [06_FRONTEND_RECONSTRUCTION.md](06_FRONTEND_RECONSTRUCTION.md) |
| `frontend/src/views/admin/SystemLogsView.vue`, `VectorObservabilityView.vue` | System logs & vector search observability | [06_FRONTEND_RECONSTRUCTION.md](06_FRONTEND_RECONSTRUCTION.md) |

---

## 5. Testing, Deployment & Orchestration

| Source Path | Role / Responsibility | Primary Reconstruction Doc |
|---|---|---|
| `pytest.ini` | Pytest discovery config (`testpaths = tests`) | [12_TESTING_AND_VALIDATION.md](12_TESTING_AND_VALIDATION.md) |
| `tests/*.py` (21 files) + `tests/benchmarks/test_golden_benchmark.py` | Python unit, integration, live DB, and benchmark tests | [12_TESTING_AND_VALIDATION.md](12_TESTING_AND_VALIDATION.md) |
| `frontend/tests/auditApi.test.js`, `chatSession.test.js` | Node.js `node:test` frontend unit tests (11 tests) | [12_TESTING_AND_VALIDATION.md](12_TESTING_AND_VALIDATION.md) |
| `main.py`, `run_ingestion.py`, `app.py` | 6-mode ETL CLI (`main.py`), ingestion wrapper, legacy Streamlit (`app.py`) | [08_DOCUMENT_INGESTION_RECONSTRUCTION.md](08_DOCUMENT_INGESTION_RECONSTRUCTION.md) |
| `Dockerfile`, `docker-compose.yml`, `deploy.sh` | Multi-stage Docker build & production launcher | [13_DEPLOYMENT_AND_OPERATIONS.md](13_DEPLOYMENT_AND_OPERATIONS.md) |
| `run_dashboard.bat`, `run_dashboard.sh`, `.env.example`, `requirements.txt` | Local dev launchers, env template, Python dependencies | [13_DEPLOYMENT_AND_OPERATIONS.md](13_DEPLOYMENT_AND_OPERATIONS.md) |
| `README.md`, `docs/ARCHITECTURE_AND_SYSTEM_FLOW.md` | Project README & existing architecture notes | [00_RECONSTRUCTION_OVERVIEW.md](00_RECONSTRUCTION_OVERVIEW.md) |
