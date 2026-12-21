# Project Inventory

## Absolute Project Root
```
C:\Users\arkadjie\Documents\Documents\MAGANG BOSSS\IT\RAG
```

## Complete Directory Tree (First-Party Source Only)

```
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
├── api/                              # FastAPI routers
│   ├── __init__.py
│   └── routers/
│       ├── __init__.py
│       ├── auth.py                   # SIPETRA SSO + mock login
│       ├── data_viewer.py            # Publication & table explorer API
│       ├── ingestion.py              # Scraper job controller
│       └── system_telemetry.py       # Health, vector stats, search playground
├── app.py                            # Streamlit web GUI (legacy/demo)
├── chatbot/                          # AI Chatbot core
│   ├── __init__.py
│   ├── api.py                        # FastAPI app + lifespan + SSE streaming
│   ├── bot.py                        # BPSChatbot orchestrator
│   ├── cli.py                        # CLI interface
│   ├── config.py                     # Chatbot configuration (Pydantic)
│   ├── llm_client.py                 # Multi-provider LLM client
│   ├── memory.py                     # ChatSession + SessionManager
│   ├── prompt_templates.py           # System prompts + RAG context formatting
│   ├── rag_feeder.py                 # RAG context feeder with hybrid retrieval
│   └── README.md                     # Chatbot module docs
├── config/                           # Core configuration
│   ├── __init__.py
│   ├── database.py                   # PostgreSQL connection manager
│   └── settings.py                   # Pydantic Settings (singleton)
├── data_publikasi/                   # Raw PDF storage (586 files, ~2.7 GB)
│   └── demak/
│       ├── 2007/...                  # Year/month organized
│       └── ... (2007-2026)
├── database/                         # Local storage artifacts
│   ├── chroma_store/                 # ChromaDB persistent (7 files)
│   ├── documents/                    # Per-document JSON (580 files)
│   ├── narratives/                   # Per-narrative JSON (187,809 files)
│   ├── tables/                       # Per-table JSON (31,020 files)
│   ├── bps_documents.json            # Master catalog (1.5 GB)
│   ├── bps_registry.db               # SQLite registry (455 KB)
│   ├── laporan_bukti_nyata.json      # Evidence report (13 KB)
│   └── tables_index.db               # Legacy SQLite index (12 MB)
├── deploy.sh                         # Docker deployment script
├── docker-compose.yml                # Multi-service orchestration
├── Dockerfile                        # Multi-stage build (Node + Python)
├── docs/                             # Technical documentation
├── frontend/                         # Vue 3 + Vite + Tailwind SPA
│   ├── package.json
│   ├── vite.config.js
│   ├── src/
│   │   ├── main.js, App.vue, router.js
│   │   ├── components/admin/data-explorer/
│   │   ├── lib/api.js, chatSession.js
│   │   └── views/public/, admin/
│   └── tests/
├── logs/                             # Loguru rotating logs
├── main.py                           # Master ETL orchestrator (3 modes)
├── modules/                          # Core processing modules
│   ├── extraction/                   # PDF table/text/OCR extraction
│   ├── ingestion/                    # BPS API client, parser, registry
│   ├── retrieval/                    # HybridRetriever, entity dictionary
│   ├── storage/                      # doc_store, vector_store, postgres_store
│   ├── structuring/                  # JSON builder (RAG chunks)
│   └── vectorization/                # Embedder with PG cache
├── pytest.ini                        # Pytest config
├── requirements.txt                  # Python dependencies
├── run_dashboard.bat                 # Windows 1-click launcher
├── run_dashboard.sh                  # Linux 1-click launcher
├── scripts/                          # 60+ operational scripts
├── tests/                            # Pytest test suite
└── README.md                         # Project overview + changelog
```

## Key File Descriptions

| Path | Type | Description |
|------|------|-------------|
| `main.py` | Orchestrator | Master ETL pipeline with 3 modes: statis (20 pubs), all (100 pubs), test (single) |
| `chatbot/api.py` | FastAPI App | Unified backend serving Public Chat, Admin APIs, Vue SPA, SIPETRA auth |
| `chatbot/bot.py` | Chatbot Core | Intent routing, streaming, session management, citation persistence |
| `chatbot/rag_feeder.py` | RAG Pipeline | Hybrid retrieval → batch table preview → link resolution → context formatting |
| `chatbot/llm_client.py` | LLM Gateway | Multi-provider (Gemini primary, OpenAI/Groq/Ollama fallbacks), 429/404 cooldown |
| `chatbot/memory.py` | Session Store | PostgreSQL-backed chat history with bounded loading (max_turns × 2) |
| `modules/extraction/table_extractor.py` | PDF Tables | pdfplumber grid + borderless heuristic, watermark filtering, column splitting |
| `modules/extraction/table_cleaner.py` | Data Cleaning | StatisticalCell schema, NIL vs ZERO, revision marks, Indonesian number parsing |
| `modules/extraction/ocr_handler.py` | OCR Fallback | RapidOCR (ONNX) for scanned/vector-flattened PDFs |
| `modules/ingestion/bps_api_client.py` | BPS API | Official webapi.bps.go.id client with 429 backoff, static/dynamic table ingestion |
| `modules/ingestion/bps_table_parser.py` | Table Parser | HTMLParser for colspan/rowspan, taxonomy resolution (Menu→Submenu→Subsubmenu) |
| `modules/retrieval/hybrid_search.py` | Hybrid Search | pgvector HNSW + FTS tsvector + RRF (k=60), entity pre-filtering |
| `modules/storage/postgres_store.py` | PG Store | Vector upsert, HNSW/GIN index management, statistical_tables CRUD |
| `modules/storage/vector_store.py` | Vector Facade | Multi-backend: PostgreSQL (primary) → ChromaDB → SQLite native |
| `modules/vectorization/embedder.py` | Embeddings | SentenceTransformer + 2-tier cache (memory + PostgreSQL embedding_cache) |
| `modules/structuring/json_builder.py` | RAG Chunks | Row-to-text synthesis with Indonesian formatting, deterministic chunk IDs |
| `frontend/src/views/public/PublicChatView.vue` | Public UI | Streaming chat, citations accordion, quick prompts, filter controls |
| `frontend/src/views/admin/IngestionHubView.vue` | Admin Ingestion | Real-time job progress, 5 pipeline modes, stop button, log console |
| `frontend/src/views/admin/DataExplorerView.vue` | Admin Data | 3 tabs (Publications, PDF Tables, API Tables), Proof of Data drawer, Cross-check modal |

## Excluded from Deep Reading (Dependency/Build Artifacts)
- `node_modules/` - npm dependencies
- `.venv/` / `venv/` - Python virtual environments
- `__pycache__/` / `.pytest_cache/` - Python bytecode & test cache
- `dist/` / `build/` - Frontend build output
- `.next/` - Next.js cache (not used)
- `coverage/` / `htmlcov/` - Test coverage reports
- `RAG_BPS_DEMAK_AUDIT_EXPORT/` - Exported audit archive
- `scratch/` - Temporary analysis scripts
