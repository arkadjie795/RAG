# Technology and Dependency Map

**Project:** RAG BPS Demak – Sahabat Data BPS  
**Audit Date:** 2026-12-16

---

## Core Technology Stack

| Layer | Technology | Version | Purpose |
|-------|------------|---------|---------|
| **Backend Runtime** | Python | 3.12.10 (dev) / 3.11-slim (Docker) | Primary language |
| **Web Framework** | FastAPI | 0.162.2 | API server, SSE, SPA serving |
| **ASGI Server** | Uvicorn | 0.28.0+ | Production server |
| **Validation** | Pydantic / Pydantic-Settings | 2.6+ / 2.2+ | Config validation, env loading |
| **Database Driver** | psycopg2-binary | 2.9.13 | PostgreSQL driver |
| **Vector Extension** | pgvector | 0.5.1 (runtime) / 0.2.5 (pkg) | Vector type + HNSW index |
| **HTTP Client** | httpx | 0.28.1 | Async HTTP client |
| **Logging** | loguru | 0.7.3 | Structured logging |
| **Embeddings** | sentence-transformers | 6.0.0 | Embedding generation |
| **ML Backend** | torch | 2.13.0 (CPU) | ML backend |
| **PDF Processing** | pdfplumber | 0.11.10 | PDF table extraction |
| **PDF Text** | pypdf / pdfminer.six | 4.1.0 / 20231228 | PDF text extraction |
| **Vector DB Fallback** | chromadb | 1.5.9 | Vector DB fallback |
| **Data Processing** | pandas / numpy | 3.0.5 / 2.5.2 | Data processing |
| **Env Loading** | python-dotenv | 1.0.1 | Env file loading |
| **HTML Parsing** | beautifulsoup4 / lxml | 4.12.3 / 5.1.0 | HTML parsing |

---

## Frontend Stack

| Package | Version | Purpose |
|---------|---------|---------|
| Vue | 3.5.x | Reactive UI framework |
| Vite | 5.x/8.x | Build tool & dev server |
| Vue Router | 4.x | SPA routing |
| Tailwind CSS | 3.4.x | Utility-first CSS |
| lucide-vue-next | latest | Icon library |

---

## Database

| Component | Version | Purpose |
|-----------|---------|---------|
| PostgreSQL | 16 (server) | Primary DB |
| pgvector | 0.8.1 | Vector extension |
| HNSW Index | Built-in | Cosine similarity search |
| GIN Index | Built-in | Full-text search (tsvector) |
| SQLite | 3.x | Local registry, fallback vector store |

---

## AI/ML

| Component | Version/Model | Purpose |
|-----------|---------------|---------|
| SentenceTransformer | paraphrase-multilingual-MiniLM-L12-v2 | 384-dim embeddings |
| Google Gemini | gemini-3.1-flash-lite (primary) | LLM generation |
| OpenAI | gpt-4o-mini (fallback) | LLM generation |
| Groq | llama-3.3-70b-versatile (fallback) | LLM generation |
| Ollama | llama3 (local fallback) | LLM generation |

---

## Infrastructure & Deployment

| Tool | Version | Purpose |
|------|---------|---------|
| Docker | 24+ | Containerization |
| Docker Compose | v2 | Multi-service orchestration |
| Node.js | 20 Alpine | Frontend build stage |
| Python | 3.11-slim | Backend runtime |

---

## Missing Dependencies (Not in requirements.txt)

| Package | Import Location | Impact |
|---------|----------------|--------|
| `pymupdf` (fitz) | `modules/extraction/ocr_handler.py:12`, `api/routers/data_viewer.py`, `scripts/reextract_recent_anomalies.py` | OCR fallback, page count |
| `rapidocr-onnxruntime` | `modules/extraction/ocr_handler.py:13` | OCR fallback |
| `reportlab` | `batch_process_10_publications.py:23-26` | PDF generation |
| `streamlit` | `app.py:14` | Legacy Streamlit GUI |
| `pandas` | Multiple modules | **INSTALLED but missing from requirements.txt** |

---

## Configuration Management

| Mechanism | Files | Scope |
|-----------|-------|-------|
| Pydantic Settings | `config/settings.py`, `chatbot/config.py` | Type-safe env loading with defaults |
| Environment file | `.env` (gitignored), `.env.example` | Runtime secrets & overrides |
| Docker Compose env | `docker-compose.yml: environment:` | Container orchestration config |
| Frontend build-time | `frontend/.env` (if any) | Vite injects at build |

---

## Key Technical Decisions

1. **Multi-backend Vector Store**: PostgreSQL pgvector (primary) → ChromaDB → SQLite native fallback (`modules/storage/vector_store.py:21-35`)
2. **Hybrid Retrieval**: Dense (HNSW) + Lexical (FTS tsvector) fused via RRF (`modules/retrieval/hybrid_search.py`)
3. **Statistical Integrity**: `StatisticalCell` preserves NIL (`-`), ZERO (`0`), NEGLIGIBLE (`0,0`), REVISED (`r`), PROVISIONAL (`*`) (`modules/extraction/table_cleaner.py`)
4. **Indonesian Number Formatting**: Dot thousands, comma decimals (`1.234,56`) throughout (`json_builder.py`, `data_viewer.py`)
5. **Dual-Portal Architecture**: Single FastAPI serves both `/` (Public) and `/admin` (Admin) via SPA fallback (`chatbot/api.py:196-225`)
6. **Persistent Embedding Cache**: PostgreSQL `embedding_cache` table with MD5 content addressing (`modules/vectorization/embedder.py:73-119`)
7. **SIPETRA SSO Integration**: OAuth2 with Laravel Passport-compatible token exchange (`api/routers/auth.py`)
8. **Batch Processing**: N+1 query elimination via `IN` clauses for table previews & link resolution (`chatbot/rag_feeder.py:108-170`, `229-284`)

---

*End of Technology and Dependency Map*