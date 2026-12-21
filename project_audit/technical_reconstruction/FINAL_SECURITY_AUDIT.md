# Final Security Audit — Sahabat Data BPS Demak (RAG3321)

**Audit Date:** 2026-12-19  
**Auditor:** Antigravity (Independent Verification)

---

## 1. Security Controls Matrix

| Control Area | Implementation & Evidence | Status |
|---|---|---|
| **JWT Signing & Integrity** | `api/routers/auth.py` signs tokens using HMAC-SHA256 (`header.payload.signature`) with `hmac.compare_digest`. Tampered tokens rejected (`test_signed_jwt_and_tamper_rejection`). | **VERIFIED** |
| **JWT Expiration & Revocation** | `exp` (`ADMIN_TOKEN_TTL_SECONDS`, default `86400`s) enforced in `verify_token()`; `/api/auth/logout` adds `jti` to `_REVOKED_JTIS`. | **VERIFIED** |
| **Secret Management** | `_get_jwt_secret()` raises `RuntimeError` in `APP_ENV=production` if `ADMIN_JWT_SECRET` is missing or equals placeholder; dev uses per-process `secrets.token_hex(32)`. Hardcoded `DB_PASSWORD`, `DB_USERNAME`, `BPS_API_KEY` fallbacks removed from `config/settings.py`, `bps_api_client.py`, `docker-compose.yml`. | **VERIFIED** |
| **Production Mock-Login Guard** | `is_dev_auth_enabled()` blocks `/api/auth/mock-login` (`403`) and `dev_token_bps_3321` (`403`) when `APP_ENV=production`. | **VERIFIED** |
| **OAuth2 CSRF `state`** | `sipetra_redirect()` generates `secrets.token_urlsafe(24)` with 10-min TTL in `_OAUTH_STATES`; `sipetra_callback()` validates & pops `state` (`invalid_oauth_state` redirect on mismatch/missing/replay). | **VERIFIED** |
| **Role Validation** | `check_ingestion_auth()` rejects non-admin roles (`guest`, `public`, `viewer`) with HTTP `403`. | **VERIFIED** |
| **Endpoint Authorization** | Protected with `Depends(check_ingestion_auth)`: `/api/ingestion/*`, `/api/system/{vector-stats,test-search,logs}`, all `/api/audit/*` routes, and 8 `/api/data/*` admin JSON routes. Publicly preserved with justification: `/api/health`, `/api/system/health` (redacted in prod), `/api/chat`, `/api/chat/stream`, `/api/session/{id}`, `/api/auth/*`, `/api/data/publication/{doc_id}/pdf`, `/api/data/table/{table_id}/export`. | **VERIFIED** |
| **Path Traversal & CSV Injection** | `resolve_safe_publication_pdf_path()` restricts PDF reads to allowed roots; `_sanitize_csv_cell()` neutralizes formula prefixes (`=`, `+`, `-`, `@`). | **VERIFIED** |
| **SQL Injection** | Parameterized queries (`%s` / `?`) used across `postgres_store.py`, `hybrid_search.py`, `audit_store.py`, `data_viewer.py`, `registry.py`. | **VERIFIED** |
| **Prompt Injection Defense** | `DATA_QUERY_PROMPT_TEMPLATE` includes `KEAMANAN PROMPT:` instructing the LLM to ignore override/exfiltration instructions inside user queries or retrieved text. | **VERIFIED** |
| **CORS** | Explicit `ALLOWED_ORIGINS` whitelist in `chatbot/api.py:105-114` (no wildcard `*`). | **VERIFIED** |

---

## 2. Residual Security Considerations (Non-Blocking for Intranet Demo, Recommended Before Public Exposure)
1. **In-Memory Session/Revocation Store:** `_ACTIVE_SESSIONS`, `_REVOKED_JTIS`, and `_OAUTH_STATES` are process-local (`auth.py`). Keep single-worker Uvicorn or migrate to Redis/PostgreSQL for multi-worker deployments.
2. **SSO Query-Param Token Handover:** `sipetra_callback()` redirects to `/admin/ingestion?token={session_token}` (`router.js` strips `?token` immediately into `localStorage`). For public-internet deployment, migrate to `HttpOnly` cookie or one-time code exchange.
3. **No Built-In Rate Limiting:** FastAPI has no per-IP rate limiter (`slowapi` / Nginx `limit_req` recommended if exposed externally).
4. **Public BPS Artifact Endpoints:** `/api/data/publication/{doc_id}/pdf` and `/api/data/table/{table_id}/export` remain intentionally unauthenticated so public chat citations and `<a :href>` links work without header injection.
