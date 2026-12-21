# Known Issues and Limitations

## Critical Issues (P0)

### 1. SQLite Vector Fallback O(N) Performance
- **Location**: `modules/storage/vector_store.py:239-283`
- **Impact**: Falls back to SQLite native vector store which loads ALL vectors into memory and computes cosine similarity in Python loop
- **Measured**: 15-40 seconds for 300k vectors; 2-4 GB RAM spike
- **Status**: Known since Nov 2026 audit; not fixed
- **Workaround**: Ensure PostgreSQL + pgvector always available

### 2. No Deterministic Mathematical Engine
- **Location**: `chatbot/bot.py` → `LLMClient.generate()`
- **Impact**: Statistical calculations delegated to probabilistic LLM
- **Evidence**: LLM makes arithmetic errors (e.g., 54,120 - 53,900 = 320 instead of 220)
- **Status**: Not addressed; requires Deterministic Answer Engine (Phase 2 plan)

### 3. Chat Session In-Memory Only (No Redis)
- **Location**: `api/routers/auth.py:_ACTIVE_SESSIONS`, `chatbot/memory.py:SessionManager`
- **Impact**: Sessions lost on restart; no horizontal scaling; no token expiry
- **Workaround**: Single-container deployment only

## High Issues (P1)

### 4. PDF Extraction Quality Variance
- Borderless tables column detection fails; merged cells heuristic not 100%; watermark leaks; OCR ~70% accuracy
- Mitigation: Quality warnings in Proof of Data drawer

### 5. Embedding Cache No Invalidation
- 228,800 cached embeddings never expire; model updates require manual cache clear
- Workaround: Delete `embedding_cache` table rows or restart with new model name

### 6. BPS Web API Rate Limiting
- 429 responses trigger backoff but can stall ingestion for minutes
- Current: Retry-After header support + exponential backoff (max 60s)
- Gap: No circuit breaker; no concurrent request limiting

### 7. Cross-Check Heuristic Matching
- Keyword-based matching misses relevant PDF tables; false positives
- Current: 5 keywords max; stopword filtering
- Gap: No semantic matching (could use embeddings)

### 8. Large Master Catalog Memory Risk
- `modules/storage/doc_store.py:_read_db()` loads `bps_documents.json` (1.5 GB)
- Impact: OOM risk on memory-constrained hosts
- Current: 580 individual doc JSONs exist; master catalog redundant
- Fix: Deprecate master catalog; use individual files only

## Medium Issues (P2)

### 9. No Automated Test Coverage for Core Pipeline
- 27 tests blocked by missing `pandas`; PDF extraction, table cleaning, structuring untested

### 10. No CI/CD Pipeline
- Manual `deploy.sh` only; no GitHub Actions, no automated testing

### 11. No Rate Limiting on Public Endpoints
- Endpoints: `/api/chat/stream`, `/api/chat`, `/api/auth/*`
- Risk: DoS via token generation or streaming abuse

### 12. Single-Container Deployment Limits Scaling
- In-memory `_ACTIVE_SESSIONS` and `SessionManager` prevent horizontal scaling
- Fix Required: Redis for sessions + token store; stateless workers

### 13. No Secrets Manager Integration
- Current: `.env` file on host filesystem
- Risk: Host compromise exposes all secrets
- Fix: HashiCorp Vault, AWS Secrets Manager, or Docker secrets

### 14. Chat Tables Unpartitioned
- Tables: `chat_sessions`, `chat_messages`
- Risk: Unbounded growth; query performance degrades
- Fix: Partition by `created_at` month; archive old sessions

### 15. No Automated Vacuum/Analyze Monitoring
- PostgreSQL: Relies on autovacuum; no monitoring of bloat

### 16. Frontend Build Not in CI
- `npm run build` works locally but not verified in pipeline

### 17. LLM Prompt Injection Risk
- `chatbot/prompt_templates.py` - user query directly interpolated
- Mitigation: Input sanitization minimal; relies on LLM instruction following

### 18. No Request Timeout on LLM Calls
- `chatbot/llm_client.py` - `httpx.Client(timeout=60.0)`
- Risk: Hung requests block worker threads

### 19. SIPETRA Redirect URL Fixed
- `api/routers/auth.py:173` - `frontend_dest = f"/admin/ingestion?token={session_token}"`
- Risk: Open redirect if token parameter manipulated (low - token validated server-side)

### 20. No Database Connection Pooling
- Current: `psycopg2` new connection per request via `get_db_cursor()`
- Impact: Connection overhead under load
- Fix: `psycopg2.pool.ThreadedConnectionPool`

## Limitations by Design

| Limitation | Reason | Acceptable? |
|------------|--------|-------------|
| Public chat no auth | Public service requirement | Yes |
| Mock LLM mode | Offline development | Yes |
| Single PDF per publication | BPS catalog structure | Yes |
| Indonesian-only FTS | Target locale | Yes |
| 14 kecamatan hardcoded | BPS Demak scope | Yes |
| No multi-tenancy | Single-org deployment | Yes |

## Dependency Risks

| Dependency | Version | Risk | Mitigation |
|------------|---------|------|------------|
| `torch` | 2.15.0 CPU | Large binary; CUDA not used | Use `--index-url pytorch.org/whl/cpu` |
| `sentence-transformers` | 6.3.0 | Heavy; downloads model on first run | HF cache volume persists |
| `chromadb` | 1.5.9 | Rust bindings; fallback to SQLite | Multi-backend facade handles |
| `pdfplumber` | 0.10.4 | PDF parsing edge cases | OCR fallback for failures |
| `rapidocr-onnxruntime` | Latest | ONNX Runtime CPU; large binary | Optional (fallback only) |
| `psycopg2-binary` | 2.9.13 | Binary wheel | Works in Docker |

## Unverified Claims (Need Validation)

| Claim | Source | Status |
|-------|--------|--------|
| "Sub-5ms cosine search" | README, Architecture doc | Not benchmarked in audit |
| "100% page extraction" | README | Verified for digital PDFs; OCR fallback for scanned |
| "Zero-hallucination" | Engineering Audit | False - LLM still hallucinates calculations |
| "Enterprise ready" | Multiple docs | Partial - missing monitoring, scaling, secrets mgmt |