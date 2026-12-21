# Phase 4 — Implementation Changelog

**Date:** 2026-12-19  
**Branch:** `main...origin/main`  
**Recovery Checkpoint:** `scratch/backups_phase4/` (19 files backed up prior to editing).

---

## Priority 1: Git Index Conflict Resolution (`chatbot/rag_feeder.py`)
- **Original Problem:** `git status` reported `UU chatbot/rag_feeder.py` (3 unmerged stages in index: `:1:` base `aa2076f9`, `:2:` HEAD `86263e80`, `:3:` stash `1666c1a8`) even after conflict markers were removed in Phase 2.
- **Root Cause:** `git add` had not been executed after removing conflict markers in the working tree.
- **Technical Solution:** Verified `git diff --ours chatbot/rag_feeder.py` showed zero differences against stage `:2:` (`Updated upstream`, 952 lines including `"timings": {"search_ms", "enrich_ms", "total_ms"}` required by `chatbot/bot.py` and `tests/test_chat_latency.py`), then resolved the index with `git add chatbot/rag_feeder.py` without creating a commit.
- **Result:** `git ls-files -u` is empty; `chatbot/rag_feeder.py` shows `M ` (resolved) instead of `UU`.

---

## Priority 2: Security Remediation (`RISK-01`, `RISK-02`, `RISK-03`)
- **Original Problem:** (1) Admin endpoints across `/api/data/*`, `/api/system/*`, `/api/audit/*` GET routes, and `/api/ingestion/status` lacked authentication; (2) `api/routers/auth.py`, `config/settings.py`, `modules/ingestion/bps_api_client.py`, and `docker-compose.yml` contained hardcoded credential fallbacks (`supersecret_jwt_bps_demak_3321`, `bpsdemak`, `demak3321`, BPS API key); (3) role claim was unchecked.
- **Files Changed:**
  - `api/routers/auth.py`: Replaced static `"supersecret_jwt_bps_demak_3321"` fallback with `_get_jwt_secret()` (production raises `RuntimeError` if `ADMIN_JWT_SECRET` is unset or equals placeholder; dev uses per-process `secrets.token_hex(32)`); set `"role": "admin"` on SIPETRA SSO user payload.
  - `api/routers/ingestion.py`: Added role validation (`admin`, `staff`, `editor`, `pegawai`) in `check_ingestion_auth`; protected `GET /api/ingestion/status` with `Depends(check_ingestion_auth)`.
  - `api/routers/system_telemetry.py`: Protected `/vector-stats`, `/test-search`, and `/logs` with `Depends(check_ingestion_auth)`. Preserved `GET /api/system/health` as public healthcheck while reading `settings.DB_HOST`/`DB_PORT` and redacting host/error details when `APP_ENV=production`.
  - `api/routers/audit.py`: Protected `/summary`, `/findings`, `/findings/{finding_id}`, `/run-status`, and `/authority-rules` with `Depends(check_ingestion_auth)`.
  - `api/routers/data_viewer.py`: Protected all 8 admin JSON endpoints (`/publications`, `/publication/{doc_id}/tables`, `/publication/{doc_id}/verify`, `/publication/{doc_id}/conversion-preview`, `/tables`, `/table/{table_id}`, `/bps-tables`, `/bps-tables/{table_id}/cross-check`) with `Depends(check_ingestion_auth)`. Preserved `HEAD/GET /publication/{doc_id}/pdf` (path-traversal guarded) and `GET /table/{table_id}/export` (CSV formula-injection sanitized) as public BPS artifact endpoints used by direct `<iframe src>` / `<a href>` links.
  - `config/settings.py`, `modules/ingestion/bps_api_client.py`, `docker-compose.yml`, `.env.example`: Removed hardcoded `DB_USERNAME`, `DB_PASSWORD`, `BPS_API_KEY`, and `ADMIN_JWT_SECRET` defaults; defaulted `docker-compose.yml` to `APP_ENV=production`, `ENABLE_MOCK_LOGIN=false`; documented `BPS_API_KEY` in `.env.example`.
  - `tests/test_auth_security.py`, `tests/test_audit_router.py`, `tests/test_backend_api_routers.py`, `tests/test_data_viewer_human_readable.py`: Added `401`/`403`/role/production-secret/authorized-JWT tests (10 tests in `test_auth_security.py`) and passed `ADMIN_HEADERS` to existing authorized endpoint tests without altering data assertions.
- **Limitation:** In-memory `_ACTIVE_SESSIONS`, `_REVOKED_JTIS`, and `_OAUTH_STATES` remain single-worker; SIPETRA callback still passes token via redirect query param (`/admin/ingestion?token=...`).

---

## Priority 3: Database Outage Handling (`RISK-10`)
- **Original Problem:** `POST /api/chat` and `POST /api/chat/stream` raised unhandled HTTP `500` (`psycopg2.OperationalError`) when PostgreSQL was unreachable because `HybridRetriever.search()` fell back to `PostgresVectorStore.search_with_prefilter()` on connection timeouts.
- **Files Changed:**
  - `config/database.py`: Added `DatabaseUnavailableError` and `is_db_connection_error()`.
  - `modules/retrieval/hybrid_search.py`: Raises `DatabaseUnavailableError` immediately on PostgreSQL connection/timeout errors (preventing a second 10s timeout and preventing fallback masking), while preserving dense fallback for non-connection SQL errors.
  - `chatbot/rag_feeder.py`: Converts `vector_store.search_with_prefilter()` connection failures to `DatabaseUnavailableError`.
  - `chatbot/bot.py`: `stream_ask()` catches `DatabaseUnavailableError` and yields `{"type": "error", "error_code": "DB_UNAVAILABLE", "message": ...}` without invoking `self.llm.stream_generate()`.
  - `chatbot/api.py`: `POST /api/chat` catches `DatabaseUnavailableError` / DB connection failures and returns HTTP `503` JSON (`detail` in Indonesian, zero raw `psycopg2` exceptions leaked).
  - `frontend/src/lib/api.js`: `streamPublicChatMessage()` throws on `parsed.type === 'error'` outside the JSON-parse `try/catch`, enabling `PublicChatView.vue` fallback/error display instead of hanging or showing blank output.
  - `tests/test_db_outage_and_llm.py` & `frontend/tests/auditApi.test.js`: Added outage regression tests (no fabricated answers, HTTP 503, SSE error event, frontend error throw).

---

## Priority 4: LLM Provider Configuration (`RISK-11`)
- **Original Problem:** `.env` configured `GROQ_MODEL=llama-3.1-8b-instant`, yet `llm_client.py:209` used `GROQ_FALLBACK_MODELS = ["llama-3.3-70b-versatile"]` alone, causing HTTP `404` on `llama-3.3-70b-versatile` without trying `GROQ_MODEL`; missing API keys silently fell back to mock mode.
- **Files Changed:**
  - `chatbot/config.py`: Aligned default `GROQ_MODEL = "llama-3.1-8b-instant"` (matching `.env.example`) and `GROQ_FALLBACK_MODELS = ["llama-3.1-8b-instant", "llama-3.3-70b-versatile"]`, keeping `LLM_PROVIDER = "gemini"` as default.
  - `chatbot/llm_client.py`: Ordered Groq candidates `[bot_config.GROQ_MODEL, *GROQ_FALLBACK_MODELS, *groq_fallback_models]` (deduplicated); returned explicit configuration errors when `GEMINI_API_KEY`/`OPENAI_API_KEY`/`GROQ_API_KEY` are missing instead of silently running mock mode; failed fast with explicit credential error on HTTP `401`/`403`.
  - `tests/test_db_outage_and_llm.py`: Added config & mock-HTTP tests for provider defaults, Groq model priority, missing API key errors, and `401` fail-fast behavior.
