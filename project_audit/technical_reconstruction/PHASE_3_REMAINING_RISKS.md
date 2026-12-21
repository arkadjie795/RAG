# Phase 3 — Remaining Risks & Production Blockers

**Assessment Date:** 2026-12-19  
**Scope:** Security, environment, configuration, dependency, and operational risks remaining after Phase 2 stabilization.

---

## 1. Critical / High Risks Before Production Deployment

| ID | Severity | Component / File | Finding & Evidence | Impact | Required Remediation |
|---|---|---|---|---|---|
| **RISK-01** | **RESOLVED (Phase 4)** | `api/routers/data_viewer.py`, `api/routers/system_telemetry.py`, `api/routers/audit.py`, `api/routers/ingestion.py` | Protected `/api/ingestion/status`, `/api/system/{vector-stats,test-search,logs}`, all `/api/audit/*` GET routes, and all 8 `/api/data/*` admin JSON routes with `Depends(check_ingestion_auth)` + role validation. Preserved public `/api/health`, `/api/system/health` (redacted in prod), `/api/data/publication/{doc_id}/pdf`, and `/api/data/table/{table_id}/export`. | Resolved (`test_auth_security.py`: 10/10 pass) |
| **RISK-02** | **PARTIALLY RESOLVED (Phase 4)** | `api/routers/auth.py`; `docker-compose.yml` | Removed static `"supersecret_jwt_bps_demak_3321"` fallback (production fails fast via `_get_jwt_secret()`; dev uses ephemeral per-process secret); defaulted `docker-compose.yml` to `APP_ENV=production` and `ENABLE_MOCK_LOGIN=false`. | Still single-worker in-memory `_ACTIVE_SESSIONS` / `_REVOKED_JTIS` / `_OAUTH_STATES` and query-string token handover on SIPETRA callback. |
| **RISK-03** | **RESOLVED (Phase 4)** | `config/settings.py:12-16,42`; `modules/ingestion/bps_api_client.py:30`; `docker-compose.yml` | Removed hardcoded `DB_USERNAME`, `DB_PASSWORD`, and `BPS_API_KEY` fallbacks from Python settings, API client, and Compose defaults; documented `BPS_API_KEY` in `.env.example`. | Resolved (`test_no_hardcoded_production_credentials_in_settings` passes). Operators must populate `.env` before live run. |
| **RISK-04** | **HIGH (Validation)** | PostgreSQL 16 + `pgvector 0.8.1` (`10.133.21.24:5433`) | Live database and live end-to-end RAG benchmark (`test_postgres_*`, `test_chatbot_integration.py`, `test_hybrid_retrieval.py`, `test_golden_benchmark.py`) could not be executed in Phase 2/3 due to network timeout outside BPS Demak intranet. | Production data volume behavior, live SQL queries, and end-to-end RAG retrieval accuracy/citations against the 230K-chunk database remain unverified in this session. | Execute the read-only intranet validation checklist in [PHASE_3_FINAL_VERIFICATION.md](PHASE_3_FINAL_VERIFICATION.md). |

---

## 2. Medium / Low Risks

| ID | Severity | Component / File | Finding & Evidence | Impact | Required Remediation |
|---|---|---|---|---|---|
| **RISK-05** | **RESOLVED (Phase 4)** | `chatbot/rag_feeder.py` | Resolved git index `UU` state via `git add chatbot/rag_feeder.py` (`git ls-files -u` is empty). Working changes remain intentionally uncommitted. | Resolved |
| **RISK-06** | **MEDIUM** | `api/routers/auth.py` & `SIPETRA SSO` | Live OAuth2 handshake with `https://bpsdemak.com` could not be tested without live SIPETRA credentials and intranet access. | OAuth2 field mapping (`id`, `email`, `name`, `nip`, `jabatan`) from live SIPETRA API is unverified end-to-end. | Test `/api/auth/sipetra/redirect` and `/callback` in staging with valid SIPETRA client credentials. |
| **RISK-07** | **RESOLVED (Phase 4)** | `api/routers/system_telemetry.py:45-62` | Updated `/api/system/health` to read `settings.DB_HOST`/`DB_PORT` and redact host/raw error string when `APP_ENV=production`. | Resolved (`test_public_health_remains_accessible_and_redacts_in_production` passes). |
| **RISK-08** | **LOW** | `modules/extraction/ocr_handler.py` & `Dockerfile` | `pymupdf>=1.24.0` and `rapidocr-onnxruntime>=1.3.0` were added to `requirements.txt`, and `fitz` emits `FutureWarning` deprecation notice under PyMuPDF 2.0. Fresh Docker/venv installation was not executed cleanly in Phase 3. | Needs clean container build verification (`docker compose build`) to confirm wheel availability on Linux `python:3.11-slim`. | Run `docker compose build` in staging before release. |
| **RISK-09** | **LOW** | `chatbot/api.py:55` | `handle_chat_request()` contains `print(f"[API DEBUG] Timing from bot.ask: {timing}")`. | Minor stdout noise; not used by `/api/chat` FastAPI route (which calls `bot.ask` directly). | Replace with `logger.debug` in future cleanup. |
| **RISK-10** | **RESOLVED (Phase 4)** | `config/database.py`, `modules/retrieval/hybrid_search.py`, `chatbot/rag_feeder.py`, `chatbot/bot.py`, `chatbot/api.py`, `frontend/src/lib/api.js` | Added `DatabaseUnavailableError` detection; `POST /api/chat` returns HTTP `503` JSON without raw exception leakage or fabricated answers; `POST /api/chat/stream` emits SSE `error` event and `api.js` propagates it. | Resolved (`test_db_outage_and_llm.py` + `auditApi.test.js` pass). |
| **RISK-11** | **RESOLVED (Phase 4)** | `chatbot/llm_client.py`, `chatbot/config.py` | Prioritized `bot_config.GROQ_MODEL` (`llama-3.1-8b-instant`) before fallback list; added explicit missing-key configuration error and HTTP `401`/`403` fail-fast credential error. | Resolved (`test_db_outage_and_llm.py` passes). |
