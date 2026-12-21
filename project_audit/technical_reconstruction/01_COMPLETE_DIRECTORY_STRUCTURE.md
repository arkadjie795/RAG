# Complete Directory Structure

**Project Root:** C:\\Users\\arkadjie\\Documents\\Documents\\MAGANG BOSSS\\IT\\RAG  
**Audit Date:** 2026-12-16

---

## Root Directory Contents

`
RAG/
├── .agents/                          # Agent skill references (not project code)
├── .dockerignore                     # Docker ignore patterns
├── .env                              # Runtime environment (NOT committed)
├── .env.example                      # Environment template (committed)
├── .git/                             # Git repository
├── .gitattributes                    # Git LFS/config
├── .gitignore                        # Git ignore
├── .pytest_cache/                    # Pytest cache (excluded)
├── __pycache__/                      # Python bytecode (excluded)
├── api/                              # FastAPI routers (CORE)
├── app.py                            # Streamlit web GUI (LEGACY)
├── batch_process_10_publications.py  # Batch processing script
├── chatbot/                          # AI Chatbot core (CORE)
├── config/                           # Core configuration (CORE)
├── data_publikasi/                   # Raw PDF storage (DATA)
├── database/                         # Local storage artifacts (DATA)
├── deploy.sh                         # Docker deployment script
├── docker-compose.yml                # Multi-service orchestration
├── Dockerfile                        # Multi-stage build (Node + Python)
├── docs/                             # Technical documentation
├── frontend/                         # Vue 3 + Vite + Tailwind SPA (CORE)
├── logs/                             # Loguru rotating logs
├── main.py                           # Master ETL orchestrator (CORE)
├── modules/                          # Core processing modules (CORE)
├── pytest.ini                        # Pytest config
├── requirements.txt                  # Python dependencies
├── run_dashboard.bat                 # Windows 1-click launcher
├── run_dashboard.sh                  # Linux 1-click launcher
├── run_ingestion.py                  # Simple ingestion runner
├── scripts/                          # 60+ operational scripts
├── tests/                            # Pytest test suite
├── .agents/                          # Agent skill references
├── skills-lock.json                  # Skills lock file
└── README.md                         # Project overview + changelog
`

---

## Detailed Directory Breakdown

### /api - FastAPI Routers (CORE)
`
api/
├── __init__.py
└── routers/
    ├── __init__.py
    ├── auth.py                   # SIPETRA SSO + mock login
    ├── data_viewer.py            # Publication & table explorer API
    ├── ingestion.py              # Scraper job controller
    └── system_telemetry.py       # Health, vector stats, search playground
`
**Status:** ACTIVE - Core API layer

### /chatbot - AI Chatbot Core (CORE)
`
chatbot/
├── __init__.py
├── api.py                        # FastAPI app + lifespan + SSE streaming
├── bot.py                        # BPSChatbot orchestrator
├── cli.py                        # CLI interface
├── config.py                     # Chatbot configuration (Pydantic)
├── llm_client.py                 # Multi-provider LLM client
├── memory.py                     # ChatSession + SessionManager
├── prompt_templates.py           # System prompts + RAG context formatting
├── rag_feeder.py                 # RAG context feeder with hybrid retrieval
└── README.md                     # Chatbot module docs
`
**Status:** ACTIVE - Main chatbot engine

### /config - Core Configuration (CORE)
`
config/
├── __init__.py
├── database.py                   # PostgreSQL connection manager
└── settings.py                   # Pydantic Settings (singleton)
`
**Status:** ACTIVE - Central configuration

### /data_publikasi - Raw PDF Storage (DATA)
`
data_publikasi/
└── demak/
    ├── 2007/...                  # Year/month organized (2007-2026)
    └── ...
`
**Status:** ACTIVE - 586 PDFs, ~2.7 GB

### /database - Local Storage Artifacts (DATA)
`
database/
├── chroma_store/                 # ChromaDB persistent (7 files)
├── documents/                    # Per-document JSON (580 files)
├── narratives/                   # Per-narrative JSON (187,809 files)
├── tables/                       # Per-table JSON (31,020 files)
├── bps_documents.json            # Master catalog (1.5 GB)
├── bps_registry.db               # SQLite registry (455 KB)
├── laporan_bukti_nyata.json      # Evidence report (13 KB)
└── tables_index.db               # Legacy SQLite index (12 MB)
`
**Status:** ACTIVE - Local persistence layer

### /docs - Technical Documentation
`
docs/
├── ARCHITECTURE_AND_SYSTEM_FLOW.md
├── AUDIT_ARSITEKTUR_DAN_SISTEM_RAG_BPS.md
├── LAPORAN_EDUKASI_HASIL_AUDIT_MAGANG.md
├── LAPORAN_INFRAS_TEKNOLOGI_IT_BPS.md
├── LAPORAN_KOMPREHENSIF_RAG_DAN_CHATBOT_BPS.md
├── LAPORAN_SISTEM_RAG_DAN_CHATBOT.md
├── RAG3321_ENGINEERING_AUDIT_AND_IMPLEMENTATION_PLAN.md
├── audit/
├── final_independent_audit/
└── superpowers/
`
**Status:** ACTIVE - Project documentation

### /frontend - Vue 3 + Vite + Tailwind SPA (CORE)
`
frontend/
├── package.json
├── vite.config.js
├── tailwind.config.js
├── index.html
├── src/
│   ├── main.js
│   ├── App.vue
│   ├── router.js
│   ├── style.css
│   ├── components/
│   │   └── admin/data-explorer/  # 8+ components
│   ├── layouts/
│   ├── lib/
│   │   ├── api.js                # Centralized API client
│   │   └── chatSession.js        # Per-browser session ID
│   └── views/
│       ├── public/               # PublicChatView.vue
│       └── admin/                # IngestionHubView.vue, DataExplorerView.vue
└── tests/
`
**Status:** ACTIVE - Modern frontend

### /logs - Application Logs
`
logs/
└── pipeline_YYYYMMDD.log         # Daily rotating logs
`
**Status:** ACTIVE - Loguru output

### /main.py - Master ETL Orchestrator (CORE)
**Status:** ACTIVE - Main entry point

### /modules - Core Processing Modules (CORE)
`
modules/
├── __init__.py
├── extraction/                   # PDF table/text/OCR extraction
│   ├── __init__.py
│   ├── table_extractor.py        # pdfplumber + borderless + OCR fallback
│   ├── table_cleaner.py          # StatisticalCell, BPS symbol preservation
│   ├── pdf_pipeline.py           # Extraction orchestrator
│   ├── text_extractor.py         # Narrative text extraction
│   └── ocr_handler.py            # RapidOCR for scanned PDFs
├── ingestion/                    # BPS API client, parser, registry
│   ├── __init__.py
│   ├── bps_api_client.py         # Official BPS Web API client
│   ├── bps_table_parser.py       # HTML table + taxonomy parser
│   └── registry.py               # SQLite publication registry
├── retrieval/                    # HybridRetriever, entity dictionary
│   ├── __init__.py
│   ├── hybrid_search.py          # HNSW + FTS + RRF
│   └── entity_dictionary.py      # Demak kecamatan/entity extraction
├── storage/                      # doc_store, vector_store, postgres_store
│   ├── __init__.py
│   ├── doc_store.py              # Local JSON document store
│   ├── vector_store.py           # Multi-backend (PG, Chroma, SQLite)
│   ├── postgres_store.py         # PostgreSQL vector + metadata store
│   └── postgres_schema.sql       # Schema DDL (referenced)
├── structuring/                  # JSON builder (RAG chunks)
│   ├── __init__.py
│   └── json_builder.py           # Row-to-text synthesis
└── vectorization/                # Embedder with PG cache
    ├── __init__.py
    └── embedder.py               # SentenceTransformer + PG cache
`
**Status:** ACTIVE - Core processing pipeline

### /scripts - Operational Scripts (60+ files)
`
scripts/
├── audit_*.py                    # Audit/verification scripts
├── check_*.py                    # Health check scripts
├── fix_*.py                      # Data fix scripts
├── test_*.py                     # API/integration test scripts
├── verify_*.py                   # Data verification scripts
├── download_server_pdfs.py       # PDF downloader
├── reextract_recent_anomalies.py # Re-extraction
├── verify_sample_extraction.py   # Extraction quality check
└── ... (30+ more)
`
**Status:** ACTIVE - Operational tooling

### /tests - Pytest Test Suite
`
tests/
├── __init__.py
├── benchmarks/
│   └── golden_dataset.json       # 30-question evaluation set
├── test_backend_api_routers.py
├── test_bps_api_tables.py
├── test_chat_latency.py          # 21 tests (instrumentation)
├── test_chat_session_hygiene.py  # 12 tests (DB + citations)
├── test_extraction.py
├── test_pipeline_e2e.py
├── test_postgres_connection.py
├── test_postgres_schema.py
├── test_postgres_store.py
├── test_statistical_semantics.py
└── test_table_extraction_quality.py
`
**Status:** ACTIVE - Test suite

### /frontend/tests - Frontend Unit Tests
`
frontend/tests/
└── chatSession.test.js           # 4 tests via node --test
`
**Status:** ACTIVE - Frontend tests

### Deployment Files
`
deploy.sh                         # Docker deployment script
docker-compose.yml                # Multi-service orchestration
Dockerfile                        # Multi-stage build (Node + Python)
run_dashboard.bat                 # Windows 1-click launcher
run_dashboard.sh                  # Linux 1-click launcher
run_ingestion.py                  # Simple ingestion runner
requirements.txt                  # Python dependencies
pytest.ini                        # Pytest config
.env.example                      # Environment template
`

### Legacy/Inactive Files
| File | Status | Notes |
|------|--------|-------|
| app.py | LEGACY | Streamlit GUI, superseded by Vue 3 frontend |
| batch_process_10_publications.py | ACTIVE | Batch processing script |
| run_ingestion.py | ACTIVE | Simple ingestion runner |

### Excluded from Analysis (Dependencies/Build Artifacts)
- node_modules/ - npm dependencies
- .venv/ / venv/ - Python virtual environments
- __pycache__/ / .pytest_cache/ - Python bytecode & test cache
- dist/ / build/ - Frontend build output
- .next/ - Next.js cache (not used)
- coverage/ / htmlcov/ - Test coverage reports
- RAG_BPS_DEMAK_AUDIT_EXPORT/ - Exported audit archive
- scratch/ - Temporary analysis scripts
- data_publikasi/ - Large PDF storage (inventoried but not read)
- database/tables/, database/narratives/, database/documents/ - Large JSON stores (inventoried but not read)
- .agents/ - Agent skill references (not project code)

---

## File Classification Summary

| Category | Count | Status |
|----------|-------|--------|
| Core Backend (Python) | ~60 files | ACTIVE |
| Frontend (Vue/JS) | ~25 files | ACTIVE |
| API Routers | 4 files | ACTIVE |
| Core Modules | ~20 files | ACTIVE |
| Configuration | 3 files | ACTIVE |
| Test Files | ~15 files | ACTIVE |
| Scripts | ~60 files | ACTIVE |
| Deployment | 6 files | ACTIVE |
| Documentation | ~10 files | ACTIVE |
| Legacy | 1 file | LEGACY |
| Data Files | 4 dirs + large files | ACTIVE (not read) |

---

*End of Directory Structure Documentation*
