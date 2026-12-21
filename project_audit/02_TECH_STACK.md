# Technology Stack

## Programming Languages
| Language | Version | Purpose | Evidence |
|----------|---------|---------|----------|
| Python | 3.11.9 (runtime), 3.10+ (target) | Backend, ETL, ML, scripting | `Dockerfile: FROM python:3.11-slim`, `pytest.ini` |
| JavaScript/TypeScript | ES2022 / Vue 3.5 | Frontend SPA | `frontend/package.json: "vue": "^3.5.0"` |
| SQL | PostgreSQL dialect | Database queries, DDL | All `modules/storage/*.py`, `api/routers/data_viewer.py` |
| HTML/CSS | HTML5 / Tailwind CSS 3.4 | Frontend styling | `frontend/tailwind.config.js`, `frontend/src/style.css` |

## Core Frameworks & Libraries

### Backend (Python)
| Package | Version | Purpose | Source |
|---------|---------|---------|--------|
| FastAPI | 0.168.0 | Web API framework | `requirements.txt`, `chatbot/api.py` |
| Uvicorn | 0.28.0+ | ASGI server | `requirements.txt`, `Dockerfile CMD` |
| Pydantic / Pydantic-Settings | 2.6+ / 2.2+ | Config validation, env loading | `config/settings.py`, `chatbot/config.py` |
| psycopg2-binary | 2.9.13 | PostgreSQL driver | `requirements.txt`, `config/database.py` |
| pgvector | 0.2.5 | Vector type + HNSW index | `requirements.txt`, `modules/storage/postgres_store.py` |
| httpx | 0.29.0 | Async HTTP client | `requirements.txt`, `chatbot/llm_client.py`, `api/routers/auth.py` |
| loguru | 0.8.0 | Structured logging | `requirements.txt`, all modules |
| sentence-transformers | 6.3.0 | Embedding generation | `requirements.txt`, `modules/vectorization/embedder.py` |
| torch | 2.15.0 (CPU) | ML backend | `requirements.txt`, `Dockerfile: --index-url pytorch.org/whl/cpu` |
| pdfplumber | 0.10.4 | PDF table extraction | `requirements.txt`, `modules/extraction/table_extractor.py` |
| pypdf / pdfminer.six | 4.1.0 / 20231228 | PDF text extraction | `requirements.txt`, `modules/extraction/text_extractor.py` |
| rapidocr-onnxruntime | (via OCR) | OCR for scanned PDFs | `modules/extraction/ocr_handler.py` |
| chromadb | 1.5.9 | Vector DB fallback | `requirements.txt`, `modules/storage/vector_store.py` |
| pandas / numpy | 2.2.1 / 2.4.6 | Data processing | `requirements.txt`, `table_cleaner.py`, `json_builder.py` |
| python-dotenv | 1.0.1 | Env file loading | `requirements.txt`, `config/settings.py` |
| beautifulsoup4 / lxml | 4.12.3 / 5.1.0 | HTML parsing | `requirements.txt`, `bps_table_parser.py` |
| pytest | 9.2.0 | Test framework | `requirements.txt`, `pytest.ini` |

### Frontend (Vue 3)
| Package | Version | Purpose | Source |
|---------|---------|---------|--------|
| Vue | 3.5.x | Reactive UI framework | `frontend/package.json` |
| Vite | 5.x/8.x | Build tool & dev server | `frontend/vite.config.js` |
| Vue Router | 4.x | SPA routing | `frontend/src/router.js` |
| Tailwind CSS | 3.4.x | Utility-first CSS | `frontend/tailwind.config.js` |
| lucide-vue-next | latest | Icon library | `frontend/src/views/**/*.vue` |

### Database
| Component | Version | Purpose | Evidence |
|-----------|---------|---------|----------|
| PostgreSQL | 16 (server) | Primary DB | `docker-compose.yml`, `config/settings.py` |
| pgvector | 0.8.1 | Vector extension | `SELECT extversion FROM pg_extension` → `0.8.1` |
| HNSW Index | Built-in | Cosine similarity search | `CREATE INDEX ... USING hnsw (embedding vector_cosine_ops)` |
| GIN Index | Built-in | Full-text search (tsvector) | `CREATE INDEX ... USING gin (tsv)` |
| SQLite | 3.x | Local registry, fallback vector store | `modules/ingestion/registry.py`, `vector_store.py` |

### AI/ML
| Component | Version/Model | Purpose | Evidence |
|-----------|---------------|---------|----------|
| SentenceTransformer | `paraphrase-multilingual-MiniLM-L12-v2` | 384-dim embeddings | `config/settings.py: EMBEDDING_MODEL_NAME` |
| Google Gemini | `gemini-3.1-flash-lite` (primary) | LLM generation | `chatbot/config.py: GEMINI_MODEL` |
| OpenAI | `gpt-4o-mini` (fallback) | LLM generation | `chatbot/config.py: OPENAI_MODEL` |
| Groq | `llama-3.3-70b-versatile` (fallback) | LLM generation | `chatbot/config.py: GROQ_MODEL` |
| Ollama | `llama3` (local fallback) | LLM generation | `chatbot/config.py: OLLAMA_MODEL` |

### Infrastructure & Deployment
| Tool | Version | Purpose | Evidence |
|------|---------|---------|----------|
| Docker | 24+ | Containerization | `Dockerfile`, `docker-compose.yml` |
| Docker Compose | v2 | Multi-service orchestration | `docker-compose.yml` |
| Node.js | 20 Alpine | Frontend build stage | `Dockerfile: FROM node:20-alpine` |
| Python | 3.11-slim | Backend runtime | `Dockerfile: FROM python:3.11-slim` |

## Configuration Management
| Mechanism | Files | Scope |
|-----------|-------|-------|
| Pydantic Settings | `config/settings.py`, `chatbot/config.py` | Type-safe env loading with defaults |
| Environment file | `.env` (gitignored), `.env.example` | Runtime secrets & overrides |
| Docker Compose env | `docker-compose.yml: environment:` | Container orchestration config |

## Key Technical Decisions
1. **Multi-backend Vector Store**: PostgreSQL pgvector (primary) → ChromaDB → SQLite native fallback (`modules/storage/vector_store.py:21-35`)
2. **Hybrid Retrieval**: Dense (HNSW) + Lexical (FTS tsvector) fused via RRF (`modules/retrieval/hybrid_search.py`)
3. **Statistical Integrity**: `StatisticalCell` preserves NIL (`-`), ZERO (`0`), NEGLIGIBLE (`0,0`), REVISED (`r`), PROVISIONAL (`*`) (`modules/extraction/table_cleaner.py`)
4. **Indonesian Number Formatting**: Dot thousands, comma decimals (`1.234,56`) throughout (`json_builder.py`, `data_viewer.py`)
5. **Dual-Portal Architecture**: Single FastAPI serves both `/` (Public) and `/admin` (Admin) via SPA fallback (`chatbot/api.py:196-225`)
6. **Persistent Embedding Cache**: PostgreSQL `embedding_cache` table with MD5 content addressing (`modules/vectorization/embedder.py:73-119`)
7. **SIPETRA SSO Integration**: OAuth2 with Laravel Passport-compatible token exchange (`api/routers/auth.py`)
8. **Batch Processing**: N+1 query elimination via `IN` clauses for table previews & link resolution (`chatbot/rag_feeder.py:108-170`, `229-284`)
