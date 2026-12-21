# System Architecture

**Project:** RAG BPS Demak – Sahabat Data BPS  
**Audit Date:** 2026-12-16  
**Status:** COMPLETE (written based on actual source code verification)

---

## A. System Overview

### Purpose
**RAG3321 – Sahabat Data BPS Kabupaten Demak** is a dual-portal Retrieval-Augmented Generation (RAG) system serving:

1. **Public Portal** (`/`, `/chat`) — "Sahabat Data BPS" — AI chatbot for statistical queries about Kabupaten Demak
2. **Admin Portal** (`/admin/*`) — "BPS Demak Command Center" — Data ingestion, exploration, and observability

The system ingests official BPS publications (PDFs from local storage and statistical tables from BPS Web API), extracts statistical tables and narrative text, generates vector embeddings, and provides hybrid retrieval (dense + lexical) with LLM-powered answer synthesis with citations.

### Problem Solved
- Fragmented statistical data across PDF publications and BPS Web API
- No unified search interface for statistical queries about Kabupaten Demak
- Manual effort required to find specific statistics across hundreds of publications
- No citation-backed answers for statistical queries

### Scope
- **Domain:** BPS Kabupaten Demak (Domain ID: 3321)
- **Data Sources:** Local PDFs (586 files, ~2.7 GB) + BPS Web API (Domain 3321)
- **Content Types:** Statistical tables (structured) + Narrative text (unstructured)
- **Language:** Indonesian (with Indonesian number formatting: dot thousands, comma decimals)
- **Target Users:** General public (chat), BPS administrators (data management)

### Actors
| Actor | Role | Access |
|-------|------|--------|
| General Public | Query statistical data | Public Chat (`/`, `/chat`) |
| BPS Admin | Data ingestion, exploration, monitoring | Admin Portal (`/admin/*`) |

### System Boundaries
- **In Scope:** PDF extraction, BPS Web API ingestion, hybrid retrieval, LLM answer synthesis, dual-portal UI
- **Out of Scope:** Multi-tenant support, real-time streaming analytics, automatic data quality correction, multi-language support

---

## B. Overall System Architecture

### Architecture Overview

```mermaid
flowchart TD
    subgraph EXT["External Systems"]
        BPS_API[("BPS Web API\nwebapi.bps.go.id\nDomain 3321")]
        SIPETRA[("SIPETRA SSO\nbpsdemak.com")]
        GEMINI[("Google Gemini API")]
        OPENAI[("OpenAI API")]
        GROQ[("Groq API")]
        OLLAMA[("Ollama Local")]
        HF[("HuggingFace Hub")]
    end

    subgraph FRONTEND["Frontend (Vue 3 SPA)"]
        PUBLIC[("Public Portal\n/ → PublicChatView.vue")]
        ADMIN[("Admin Portal\n/admin/* → Admin Views")]
    end

    subgraph BACKEND["Backend (FastAPI)"]
        API[("FastAPI Application\nchatbot/api.py")]
        ROUTERS[("API Routers\nauth, ingestion, data, system")]
        CHATBOT[("BPSChatbot Core\nchatbot/bot.py")]
        RAG_FEEDER[("RAGFeeder\nchatbot/rag_feeder.py")]
        LLM_CLIENT[("LLMClient\nchatbot/llm_client.py")]
        MEMORY[("ChatSession/Memory\nchatbot/memory.py")]
    end

    subgraph CORE_MODULES["Core Modules"]
        EXTRACTION[("Extraction Pipeline\nmodules/extraction/")]
        INGESTION[("Ingestion Pipeline\nmodules/ingestion/")]
        RETRIEVAL[("Hybrid Retrieval\nmodules/retrieval/")]
        STORAGE[("Storage Layer\nmodules/storage/")]
        STRUCTURING[("Structuring\nmodules/structuring/")]
        VECTORIZATION[("Vectorization\nmodules/vectorization/")]
    end

    subgraph DATA_STORES["Data Stores"]
        PG[(PostgreSQL 16 + pgvector 0.8.1\npublications, statistical_tables,\nvector_chunks, embedding_cache,\nchat_sessions, chat_messages)]
        SQLITE[("SQLite\nbps_registry.db")]
        CHROMA[("ChromaDB\nfallback vector store")]
        FILES[("Local Files\nPDFs, JSON chunks")]
    end

    BPS_API --> INGESTION
    SIPETRA --> FRONTEND
    FRONTEND --> BACKEND
    BACKEND --> CORE_MODULES
    CORE_MODULES --> DATA_STORES
    DATA_STORES --> BACKEND
    LLM_CLIENT --> GEMINI
    LLM_CLIENT --> OPENAI
    LLM_CLIENT --> GROQ
    LLM_CLIENT --> OLLAMA
    VECTORIZATION --> HF
    EXTRACTION --> FILES
    INGESTION --> FILES
    STORAGE --> PG
    STORAGE -.-> CHROMA
    STORAGE -.-> SQLITE
    STORAGE --> FILES
```

### High-Level Components

| Layer | Component | Source Files | Status |
|-------|-----------|--------------|--------|
| **Frontend** | Vue 3 SPA (Vite + Tailwind) | `frontend/src/` | ✅ VERIFIED |
| **API Gateway** | FastAPI + SSE Streaming | `chatbot/api.py` | ✅ VERIFIED |
| **Routing** | Auth, Ingestion, Data, System | `api/routers/` | ✅ VERIFIED |
| **Chatbot Core** | BPSChatbot Orchestrator | `chatbot/bot.py` | ✅ VERIFIED |
| **RAG Pipeline** | RAGFeeder + HybridRetriever | `chatbot/rag_feeder.py`, `modules/retrieval/hybrid_search.py` | ✅ VERIFIED |
| **LLM Gateway** | Multi-provider Client | `chatbot/llm_client.py` | ✅ VERIFIED |
| **Session Memory** | PostgreSQL-backed Sessions | `chatbot/memory.py` | ✅ VERIFIED |
| **Extraction** | PDF → Tables + Text + OCR | `modules/extraction/` | ✅ VERIFIED |
| **Ingestion** | BPS Web API + Registry | `modules/ingestion/` | ✅ VERIFIED |
| **Retrieval** | Hybrid Search (HNSW + FTS + RRF) | `modules/retrieval/hybrid_search.py` | ✅ VERIFIED |
| **Storage** | Multi-backend (PG → Chroma → SQLite) | `modules/storage/` | ✅ VERIFIED |
| **Structuring** | Row-to-Text Synthesis | `modules/structuring/json_builder.py` | ✅ VERIFIED |
| **Vectorization** | SentenceTransformer + PG Cache | `modules/vectorization/embedder.py` | ✅ VERIFIED |
| **Orchestrator** | 6-mode ETL Pipeline | `main.py` | ✅ VERIFIED |
| **Data Audit** | Consistency & Blind-Spot Detectors | `modules/audit/` & `api/routers/audit.py` | ✅ VERIFIED |

---

## C. Data Flow Architecture

### 1. Document Ingestion & Indexing Flow
1. **Discovery & Download:** `BPSPublicationScraper` (`modules/ingestion/`) fetches publication metadata and PDFs from `demakkab.bps.go.id`, or `BPSApiClient` fetches dynamic/static tables from `webapi.bps.go.id` (`domain=3321`).
2. **Extraction & OCR:** `pdf_pipeline.py` extracts tables via `pdfplumber` (`BPSTableExtractor`) and narrative text via `text_extractor.py` / `ocr_handler.py` (`RapidOCR` + `PyMuPDF`).
3. **Cleaning & Structuring:** `TableCleaner` normalizes Indonesian/English numbers and headers; `json_builder.py` builds structured table JSON and row-to-text representations.
4. **Embedding & Persistence:** `embedder.py` generates 384-dim vectors (`paraphrase-multilingual-MiniLM-L12-v2`) with MD5 caching in `embedding_cache`, storing records in PostgreSQL (`publications`, `statistical_tables`, `vector_chunks`) and local JSON/SQLite fallbacks.

### 2. Query & Hybrid RAG Retrieval Flow
1. **Query Reception:** User submits a message to `POST /api/chat` or `POST /api/chat/stream` (`chatbot/api.py`).
2. **Session & Follow-up Resolution:** `BPSChatbot` (`chatbot/bot.py`) resolves follow-up queries using `SessionManager` (`chat_sessions`, `chat_messages`).
3. **Hybrid Retrieval (`HybridRetriever`):** `DemakEntityExtractor` extracts kecamatan (14 Demak districts) and year; PostgreSQL executes dense HNSW search (`SET LOCAL hnsw.ef_search = 300`) + lexical FTS (`tsvector` GIN), fused via RRF (`k = 60.0`).
4. **Context Assembly & Generation:** `RAGFeeder` enriches chunks with table previews and publication links, formats `DATA_QUERY_PROMPT_TEMPLATE`, and invokes `LLMClient` (sync or Gemini SSE stream).

---

## D. Storage & Database Architecture

- **Primary Store:** PostgreSQL 16 with `pgvector` (`0.8.1`), hosting 9 tables (`publications`, `statistical_tables`, `vector_chunks`, `embedding_cache`, `chat_sessions`, `chat_messages`, `data_audit_runs`, `data_inconsistencies`, `data_authority_rules`).
- **Indexes:** HNSW on `vector_chunks.embedding` (`VECTOR(384)`), GIN on `vector_chunks.tsv` (`TSVECTOR`), plus B-tree indexes on `daerah`, `tahun`, `kategori`, `tipe_konten`, `source_type`, and status columns.
- **Local Artifacts:** `data_publikasi/demak/` (PDFs), `database/tables/` (JSON table previews), `database/bps_registry.db` (SQLite registry), and `database/chroma_store/` (legacy fallback).

---

## E. Frontend & Dual-Portal Architecture

- **Single-Page Application:** Vue 3 (`^3.5.42`) + Vue Router (`^4.6.4`) + Tailwind CSS (`^3.4.17`) built with Vite (`^8.3.0`) into `frontend/dist/` and served by FastAPI (`/{full_path:path}`).
- **Public Portal (`/`):** `PublicChatView.vue` with SSE streaming, Markdown/table rendering, citation chips, and `localStorage` session persistence (`frontend/src/lib/chatSession.js`).
- **Admin Command Center (`/admin/*`):** `IngestionHubView.vue`, `DataExplorerView.vue`, and Audit views protected by SIPETRA OAuth2 / mock-login Bearer tokens.

---

## F. LLM and AI Architecture

### Providers (Configured in `chatbot/config.py`)

| Provider | Model | Status | Notes |
|----------|-------|--------|-------|
| **Gemini** | `gemini-3.1-flash-lite` | ✅ Primary | 4-model fallback chain, 429→60s cooldown, 404→300s cooldown |
| **OpenAI** | `gpt-4o-mini` | ✅ Fallback | Fallback if Gemini fails |
| **Groq** | `llama-3.3-70b-versatile` | ⚠️ PARTIAL | `GROQ_FALLBACK_MODELS` truncated to 1 model (config.py line 27-29) |
| **Ollama** | `llama3` | ✅ Fallback | Local, `OLLAMA_BASE_URL=http://localhost:11434` |
| **Mock** | — | ✅ Fallback | Deterministic dry-run when no API keys |

### LLM Client Architecture (`chatbot/llm_client.py`)

```python
class LLMClient:
    def __init__(self):
        self.provider = config.LLM_PROVIDER  # gemini/openai/groq/ollama/mock
        self.client = httpx.Client(timeout=60.0)
        self.gemini_cooldowns = {}  # per-model cooldown tracking
    
    def generate(self, prompt): ...          # Sync
    def stream_generate(self, prompt): ...   # SSE for Gemini only
    
    # Provider dispatch:
    def generate(self):
        if self.provider == "gemini": return self._call_gemini()
        elif self.provider == "openai": return self._call_openai_compatible()
        elif self.provider == "groq": return self._call_openai_compatible()
        elif self.provider == "ollama": return self._call_openai_compatible()
        else: return self._generate_mock()
```

**Fallback Chain:** Gemini (4 models) → OpenAI (1) → Groq (7 models, but truncated to 1) → Ollama → Mock

**Known Issue:** No cross-provider failover — static per-instance provider; only intra-provider model fallback.

### Prompt Engineering (`chatbot/prompt_templates.py`)

| Template | Purpose |
|----------|---------|
| `BPS_SYSTEM_PROMPT` | Persona: "Sahabat Data BPS", dual-mode instructions |
| `DATA_QUERY_PROMPT_TEMPLATE` | Grounded RAG with strict citation rules |
| `CONVERSATIONAL_PROMPT_TEMPLATE` | Friendly dialogue mode |
| `format_rag_context()` | Structured context blocks with metadata headers |

**Citation Format:** `[Doc ID: <id>, Table: <title>, Year: <year>, Kecamatan: <name>]`

---

## G. API Architecture

### Router Map

| Router | Prefix | Endpoints | Auth | Status |
|--------|--------|-----------|------|--------|
| **Public Chat** | `/api` | `POST /chat`, `POST /chat/stream`, `DELETE /session/{id}` | None | ✅ VERIFIED |
| **Auth** | `/api/auth` | `/me`, `/mock-login`, `/sipetra/redirect`, `/sipetra/callback`, `/logout` | SIPETRA OAuth2 + Mock | ⚠️ PARTIAL |
| **Ingestion** | `/api/ingestion` | `/status`, `/run`, `/stop`, `/resync/{publication_id}` | Bearer Token | ⚠️ PARTIAL (bypass tokens) |
| **Data Viewer** | `/api/data` | `/publications`, `/tables`, `/publication/{id}/verify`, `/publication/{id}/pdf`, `/table/{id}/export`, `/bps-tables`, `/bps-tables/{id}/cross-check` | None | ❌ UNPROTECTED |
| **System** | `/api/system` | `/health`, `/vector-stats`, `/test-search`, `/logs` | None | ❌ UNPROTECTED |
| **Data Audit** | `/api/audit` | `/summary`, `/findings`, `/findings/{id}`, `/run`, `/run-status`, `PATCH /findings/{id}`, `/authority-rules`, `DELETE /authority-rules/{id}` | Bearer Token (mutations) | ✅ VERIFIED |

### Auth Flow

#### Mock Login
```
POST /api/auth/mock-login {username}
→ Returns token: "bps_{username}_{timestamp}"
→ Stored in _ACTIVE_SESSIONS (in-memory dict)
→ No expiry, no revocation
→ **CRITICAL:** No ENV=dev guard
```

#### SIPETRA SSO (OAuth2 RFC 6749)
```
GET /api/auth/sipetra/redirect
  → Redirect to bpsdemak.com/oauth/authorize?client_id=...&state={state}

GET /api/auth/sipetra/callback?code={code}&state={state}
  → POST bpsdemak.com/oauth/token (form-urlencoded)
  → GET bpsdemak.com/api/user (Bearer token)
  → Create token: "bps_{username}_{timestamp}"
  → Redirect to /admin/ingestion?token={token}
```

**Security Gaps Found:**
- `JWT_SECRET` defined but **never used** for signing
- Tokens are **unsigned predictable strings**: `bps_{username}_{timestamp}`
- No expiry, no revocation
- `state` parameter **never validated** in callback
- Token passed in redirect URL query string
- `mock-login` unconditionally enabled
- `/api/data/*` and `/api/system/*` have **zero auth guards**
