# Deployment and Operations Guide

**Project:** Sahabat Data BPS Demak (RAG3321)  
**Last Verified:** 2026-12-19  
**Note:** Replaces the corrupted Cline draft that repeated `## 4. Configuration Management` 22 times and omitted Sections 5–20.

---

## 1. Deployment Architecture Overview

Sahabat Data BPS runs as a unified dual-portal web application:
- **Production (Docker):** Multi-stage container (`Dockerfile` + `docker-compose.yml` + `deploy.sh`) serving both the FastAPI REST/SSE backend and the compiled Vue 3 SPA (`frontend/dist/`) on container port `8000` (mapped to host `${APP_PORT:-8001}`).
- **Development (Local):** Dual-process setup (`run_dashboard.bat` on Windows, `run_dashboard.sh` on Linux/macOS) running FastAPI (`uvicorn chatbot.api:app` on port `8000`) + Vite dev server (`npm run dev` on port `5173`).
- **Database:** External PostgreSQL 16 + `pgvector` `0.8.1` server (configured default: `10.133.21.24:5433/bps_rag3321`), plus local persistent directories (`data_publikasi/`, `database/`, `logs/`).

---

## 2. System Requirements

| Component | Requirement | Evidence |
|---|---|---|
| **OS** | Linux (`python:3.11-slim` in Docker) or Windows 10/11 | `Dockerfile:16`, `run_dashboard.bat` |
| **Python** | Python `3.11` (Docker) or `3.12` (local dev) | `Dockerfile:16`, `run_dashboard.bat:16-17` |
| **Node.js** | Node.js `20` (`node:20-alpine` in Docker) | `Dockerfile:4` |
| **Database** | PostgreSQL 16 with `pgvector` (`0.8.1`) | `16_FINAL_DATABASE_VERIFICATION.md:4-5` |
| **System Packages (Linux)** | `build-essential`, `libpq-dev`, `curl`, `tzdata` | `Dockerfile:22-27` |
| **Timezone** | `Asia/Jakarta` | `Dockerfile:19`, `docker-compose.yml:17` |
| **Hardware** | CPU-only PyTorch supported; ~2 GB+ RAM for `MiniLM-L12-v2` + PDF/OCR | `Dockerfile:32` |

---

## 3. Dependencies (Python & Node.js)

### Python (`requirements.txt` + `Dockerfile`)
- **Web/API:** `fastapi>=0.110.0`, `uvicorn[standard]>=0.28.0`, `python-multipart>=0.0.9`, `pydantic>=2.6.0`, `pydantic-settings>=2.2.0`
- **Network/Scraping:** `requests>=2.31.0`, `httpx>=0.27.0`, `beautifulsoup4>=4.12.3`, `lxml>=5.1.0`
- **PDF/Table Extraction:** `pdfplumber>=0.10.4`, `pypdf>=4.1.0`, `pdfminer.six>=20231228`, `pandas>=2.2.1`, `numpy>=1.26.4`, `openpyxl>=3.1.2`
- **NLP/Embeddings:** `sentence-transformers>=2.5.1`, `tiktoken>=0.6.0`, `torch>=2.2.0` (Docker installs CPU wheel via `--index-url https://download.pytorch.org/whl/cpu`)
- **Database:** `psycopg2-binary>=2.9.9`, `pgvector>=0.2.5`, `chromadb>=0.4.24`
- **Utilities:** `python-dotenv>=1.0.1`, `tqdm>=4.66.2`, `loguru>=0.7.2`, `tabulate>=0.9.0`, `pytest>=7.4.0`
- **Dependencies used in code but omitted from `requirements.txt`:** `pymupdf` (`fitz`), `rapidocr-onnxruntime`, `reportlab`, `streamlit` (legacy `app.py`).

### Node.js (`frontend/package.json`)
- **Runtime:** `vue ^3.5.42`, `vue-router ^4.6.4`, `@lucide/vue ^1.49.0`, `lucide-vue-next ^1.0.0`, `clsx ^2.1.1`, `tailwind-merge ^3.7.0`
- **Build:** `vite ^8.3.0`, `@vitejs/plugin-vue ^6.0.8`, `tailwindcss ^3.4.17`, `postcss ^8.5.28`, `autoprefixer ^10.6.1`

---

## 4. Environment & Configuration Management

Configuration is loaded via `pydantic-settings` from `.env` (`config/settings.py:67-69`, `chatbot/config.py`) and `.env.example`:

| Variable | Default / Example | Purpose |
|---|---|---|
| `DB_CONNECTION`, `DB_HOST`, `DB_PORT`, `DB_DATABASE`, `DB_USERNAME`, `DB_PASSWORD`, `DB_TIMEOUT` | `pgsql`, `10.133.21.24`, `5433`, `bps_rag3321`, `bpsdemak`, `demak3321`, `10` | PostgreSQL connection (`config/settings.py:11-17`) |
| `LLM_PROVIDER` | `gemini` (options: `gemini`, `openai`, `groq`, `ollama`, `mock`) | Primary LLM backend (`chatbot/config.py:12,24`) |
| `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `GEMINI_MODEL` | `gemini-3.1-flash-lite` | Google Gemini API & model |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` | `gpt-4o-mini` | OpenAI / compatible endpoint |
| `GROQ_API_KEY`, `GROQ_MODEL` | `llama-3.3-70b-versatile` (`.env.example`: `llama-3.1-8b-instant`) | Groq API |
| `OLLAMA_BASE_URL`, `OLLAMA_MODEL` | `http://localhost:11434`, `llama3` | Local offline LLM |
| `TOP_K_CHUNKS`, `SCORE_THRESHOLD`, `MAX_TABLE_ROWS_IN_CONTEXT`, `DEFAULT_REGION` | `4`, `0.30`, `20`, `Kabupaten Demak` | RAG retrieval & context bounds |
| `HYBRID_EF_SEARCH` | `300` | HNSW `ef_search` (`chatbot/config.py:49`) |
| `SIPETRA_CLIENT_ID`, `SIPETRA_CLIENT_SECRET`, `SIPETRA_REDIRECT_URI`, `SIPETRA_BASE_URL` | `https://bpsdemak.com` | SIPETRA OAuth2 SSO |
| `ADMIN_JWT_SECRET`, `APP_PORT` | `supersecret_jwt_bps_demak_3321`, `8001` | Admin token secret & Docker host port |

---

## 5. Database Setup & Initialization

1. **PostgreSQL 16 + pgvector:** Ensure PostgreSQL 16 is running with `CREATE EXTENSION IF NOT EXISTS vector;` (`config/database.py:52-63` verifies `pg_extension`).
2. **Schema Creation:**
   - Core tables (`publications`, `statistical_tables`, `vector_chunks`, `embedding_cache`, `chat_sessions`, `chat_messages`) are initialized by `modules/storage/postgres_store.py`.
   - Audit tables (`data_audit_runs`, `data_inconsistencies`, `data_authority_rules`) are initialized idempotently by `modules/storage/audit_store.py` (`ensure_audit_schema()`).
3. **Verify Connectivity:**
   ```bash
   python -m pytest tests/test_postgres_connection.py tests/test_postgres_schema.py -p no:cacheprovider
   ```

---

## 6. Backend & Frontend Startup

### Production (Docker Compose)
```bash
bash deploy.sh
# Equivalent manual commands:
cp .env.example .env   # edit credentials first
mkdir -p data_publikasi database logs
docker compose up -d --build
docker compose ps
```
- Serves Public Chat (`http://localhost:8001/`), Admin Hub (`http://localhost:8001/admin/`), and OpenAPI Docs (`http://localhost:8001/docs`).
- Container healthcheck polls `http://localhost:8000/api/health` every 30s (`Dockerfile:48-49`).

### Development (Windows / Linux)
- **Windows:** Run `run_dashboard.bat` (starts `uvicorn chatbot.api:app --host 127.0.0.1 --port 8000` and `cd frontend && npm run dev` on port `5173`).
- **Linux/macOS:** Run `bash run_dashboard.sh` (starts `uvicorn` on `0.0.0.0:8000` and Vite on `5173`).
- **Frontend Production Build:**
  ```bash
  cd frontend && npm ci && npm run build
  ```

---

## 7. Ingestion & Storage Operations

- **CLI Pipeline (`main.py` / `run_ingestion.py`):**
  - `python main.py --mode all` (full scrape + download + extract + vectorize)
  - Supports `--mode scrape|download|extract|vectorize|api_tables|sync_links` and `--limit N`.
- **Admin UI / API Trigger:** `POST /api/ingestion/run`, `GET /api/ingestion/status`, `POST /api/ingestion/stop`, `POST /api/ingestion/resync/{publication_id}`.
- **Persistent Storage Paths:**
  - `data_publikasi/demak/`: Downloaded BPS PDFs.
  - `database/tables/`: Extracted JSON tables (`<table_id>.json`) for fast context preview loading.
  - `database/bps_registry.db`: Local SQLite registry.
  - `logs/`: Application and ingestion logs.
  - `hf_cache` Docker volume (`/root/.cache/huggingface`): Caches `paraphrase-multilingual-MiniLM-L12-v2`.

---

## 8. Logging, Monitoring & Error Handling

- **Logging:** `loguru` writes structured logs to stdout/stderr and `logs/`; inspectable via `GET /api/system/logs`.
- **Health & Telemetry Endpoints:**
  - `GET /api/health` (container healthcheck)
  - `GET /api/system/health`
  - `GET /api/system/vector-stats`
  - `POST /api/system/test-search`
- **LLM Error Handling:** `LLMClient` tracks per-model cooldowns for Gemini (`429` -> 60s, `404` -> 300s) and falls back within provider model chains (`chatbot/llm_client.py`).

---

## 9. Backup, Recovery & Troubleshooting

- **Backup Targets:**
  1. PostgreSQL dump (`pg_dump -Fc -h <DB_HOST> -p <DB_PORT> -U <DB_USERNAME> bps_rag3321 > bps_rag3321.dump`).
  2. File volumes: `data_publikasi/`, `database/`, `.env`.
- **Common Issues:**
  - *DB connection timeout (`10.133.21.24:5433`):* Verify BPS Demak intranet/VPN connectivity and `DB_HOST`/`DB_PORT` in `.env`.
  - *Slow first startup:* `SentenceTransformer` downloads/loads `paraphrase-multilingual-MiniLM-L12-v2` into `hf_cache`.
  - *Import SyntaxError in `chatbot/rag_feeder.py:947`:* Resolve the git merge conflict markers before starting `uvicorn` or running router tests.

---

## 10. Operational Security & Known Limitations

- **Hardcoded Fallbacks:** `config/settings.py` contains default DB password (`demak3321`) and BPS API key; `docker-compose.yml:36` defaults `ADMIN_JWT_SECRET`. Always override in `.env`.
- **Unprotected Admin Endpoints:** `/api/data/*` and `/api/system/*` lack auth guards, and `/api/auth/mock-login` has no `ENV=dev` guard (`11_AUTHENTICATION_AND_SECURITY.md`).
- **Single-Worker Uvicorn:** `Dockerfile` runs a single `uvicorn` worker; in-memory `_ACTIVE_SESSIONS` and ingestion job state are not shared across multiple workers.
