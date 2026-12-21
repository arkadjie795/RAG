# Final Consolidated Changelog (Phases 2–5)

**Date:** 2026-12-19  
**Branch:** `main...origin/main` (uncommitted working changes preserved; backups in `scratch/backups/` and `scratch/backups_phase4/`).

---

## Modified Source & Config Files
1. `chatbot/rag_feeder.py`: Resolved git merge conflict markers (preserving `"timings"` return dict), resolved `UU` git index state via `git add`, and converted vector store connection errors to `DatabaseUnavailableError`.
2. `chatbot/config.py`: Removed duplicate `LLM_PROVIDER = "mock"` / `GROQ_MODEL` override; aligned `GROQ_MODEL = "llama-3.1-8b-instant"` and `GROQ_FALLBACK_MODELS`.
3. `chatbot/llm_client.py`: Prioritized `bot_config.GROQ_MODEL` ahead of fallback list; returned explicit configuration errors for missing API keys instead of silent mock fallback; added fast-fail credential errors on HTTP `401`/`403`.
4. `chatbot/bot.py`: Added `'demak'` (14th kecamatan) to `_resolve_followup_query`; caught `DatabaseUnavailableError` in `stream_ask()` to emit SSE `error` event without invoking the LLM.
5. `chatbot/prompt_templates.py`: Added explicit `KEAMANAN PROMPT` anti-prompt-injection rule in `DATA_QUERY_PROMPT_TEMPLATE`.
6. `chatbot/api.py`: Handled `DatabaseUnavailableError` / DB connection failures in `POST /api/chat` with HTTP `503` JSON (no raw `psycopg2` leakage).
7. `config/database.py`: Added `DatabaseUnavailableError` and `is_db_connection_error()`.
8. `config/settings.py`: Removed hardcoded `DB_USERNAME`, `DB_PASSWORD`, and `BPS_API_KEY` fallbacks.
9. `modules/ingestion/bps_api_client.py`: Removed hardcoded `BPS_API_KEY` fallback string.
10. `modules/retrieval/hybrid_search.py`: Raised `DatabaseUnavailableError` immediately on PostgreSQL connection/timeout errors while preserving dense fallback for non-connection SQL errors.
11. `api/routers/auth.py`: Implemented HMAC-SHA256 JWT signing/verification, `exp` & `jti` logout revocation, OAuth2 CSRF `state` validation, `APP_ENV=production` guard on `mock-login`, fail-fast `_get_jwt_secret()` in production (ephemeral dev secret), and `"role": "admin"` on SIPETRA SSO users.
12. `api/routers/ingestion.py`: Removed `bps_admin_` wildcard and raw `JWT_SECRET` bypasses; added role check; protected `GET /api/ingestion/status` with `Depends(check_ingestion_auth)`.
13. `api/routers/system_telemetry.py`: Protected `/vector-stats`, `/test-search`, `/logs` with `Depends(check_ingestion_auth)`; updated `/health` to use `settings.DB_HOST`/`DB_PORT` and redact host/error details in production.
14. `api/routers/audit.py`: Protected `/summary`, `/findings`, `/findings/{finding_id}`, `/run-status`, `/authority-rules` with `Depends(check_ingestion_auth)`.
15. `api/routers/data_viewer.py`: Protected 8 admin JSON endpoints with `Depends(check_ingestion_auth)` (preserving public PDF & CSV export endpoints).
16. `requirements.txt`: Added `pymupdf>=1.24.0` and `rapidocr-onnxruntime>=1.3.0`.
17. `docker-compose.yml` & `.env.example`: Removed hardcoded credential defaults in Compose, defaulted `APP_ENV=production` & `ENABLE_MOCK_LOGIN=false`, and documented `ADMIN_TOKEN_TTL_SECONDS`, `APP_ENV`, `ENABLE_MOCK_LOGIN`, `BPS_API_KEY` in `.env.example`.
18. `frontend/src/lib/api.js`: Attached `err.status` on HTTP errors, parsed error JSON on streaming HTTP failures, flushed trailing SSE buffer on stream completion, and threw on SSE `type === 'error'`.

## Added & Updated Test Files
19. `tests/test_auth_security.py` (new, 10 tests)
20. `tests/test_db_outage_and_llm.py` (new, 6 tests)
21. `tests/test_master_rag_and_llm_e2e.py` (new, 13 tests)
22. `tests/test_backend_api_routers.py` (separated `test_system_telemetry_endpoints` into `_connected` and `_disconnected` with deterministic mocks; added `ADMIN_HEADERS`)
23. `tests/test_audit_router.py` & `tests/test_data_viewer_human_readable.py` (passed `ADMIN_HEADERS` on protected admin routes)
24. `frontend/tests/auditApi.test.js` (added SSE `error` event and trailing-buffer / HTTP 503 detail tests — 9 tests total, +4 in `chatSession.test.js` = 13 JS tests)
