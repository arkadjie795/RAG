# Phase 2 — Implementation Changelog

**Date:** 2026-12-19  
**Branch:** `main`  
**Backups:** Original pre-edit copies saved in `scratch/backups/` (`rag_feeder.py`, `config.py`, `requirements.txt`, `auth.py`, `ingestion.py`).

---

## 1. `chatbot/rag_feeder.py` — Git Merge Conflict Resolution
- **Issue:** Unresolved git merge conflict markers (`<<<<<<< Updated upstream` / `=======` / `>>>>>>> Stashed changes`) at lines 947–954 caused `SyntaxError` on import, blocking FastAPI startup and 10 Python test files.
- **Resolution:** Removed the conflict markers while preserving the `"timings": {"search_ms", "enrich_ms", "total_ms"}` return dictionary, matching lines 935–940 (`enrich_ms`, `total_ms` computation/logging) and `tests/test_chat_latency.py` contract assertions.
- **Verification:** `py -3.12 -m py_compile chatbot/rag_feeder.py`, `pytest --collect-only` (0 errors), and all 26 tests in `tests/test_chat_latency.py` pass.

## 2. `chatbot/config.py` — Duplicate `LLM_PROVIDER` & `GROQ_MODEL` Removal
- **Issue:** Lines 23–25 contained a duplicate `GROQ_MODEL` and `LLM_PROVIDER: str = "mock"`, overriding line 12 `LLM_PROVIDER: Literal[...] = "gemini"`.
- **Resolution:** Removed the duplicate lines 23–25, restoring `"gemini"` as the default `LLM_PROVIDER` while preserving `.env` / environment variable override precedence and `GROQ_FALLBACK_MODELS`.
- **Verification:** `ChatbotConfig` loads cleanly; `.env` overrides verified without exposing API keys.

## 3. `requirements.txt` — Missing Runtime Dependencies Added
- **Issue:** `pymupdf` (`fitz` / `pymupdf` imported in `modules/extraction/ocr_handler.py`, `api/routers/data_viewer.py`) and `rapidocr-onnxruntime` (imported in `modules/extraction/ocr_handler.py`) were missing from `requirements.txt`.
- **Resolution:** Added `pymupdf>=1.24.0` and `rapidocr-onnxruntime>=1.3.0` under `# PDF Processing & Extraction`. Did not add `reportlab` or `streamlit` because neither is imported in runtime modules (`chatbot/`, `api/`, `config/`, `modules/`).

## 4. `api/routers/auth.py` — Signed JWTs, OAuth2 CSRF `state`, Revocation & Prod Guard
- **Issue:** Unsigned `bps_{username}_{timestamp}` tokens, unused `JWT_SECRET`, unvalidated OAuth2 `state`, no token expiration/revocation on `/logout`, and unguarded `/api/auth/mock-login`.
- **Changes:**
  - `create_token()` now issues HMAC-SHA256 signed JWTs (`header.payload.signature`) with `iat`, `exp` (`ADMIN_TOKEN_TTL_SECONDS`, default `86400`), and `jti`.
  - `verify_token()` validates HMAC-SHA256 signature (`hmac.compare_digest`), expiration, and `_REVOKED_JTIS`.
  - `logout()` records the token's `jti` in `_REVOKED_JTIS` and removes it from `_ACTIVE_SESSIONS`.
  - `sipetra_redirect()` generates a `secrets.token_urlsafe(24)` CSRF `state` with 10-minute TTL in `_OAUTH_STATES`; `sipetra_callback()` validates and consumes it (`invalid_oauth_state` redirect on mismatch/missing).
  - Added `is_dev_auth_enabled()`; `mock_login()` now returns HTTP `403` when `APP_ENV=production` (unless `ENABLE_MOCK_LOGIN=true`).

## 5. `api/routers/ingestion.py` — Wildcard & Raw-Secret Bypass Removal
- **Issue:** `check_ingestion_auth()` allowed any token starting with `bps_admin_` or equal to raw `JWT_SECRET` or `dev_token_bps_3321` unconditionally.
- **Changes:** Removed `token.startswith("bps_admin_")` and raw `JWT_SECRET` acceptance; gated `dev_token_bps_3321` behind `is_dev_auth_enabled()` (disabled when `APP_ENV=production`).

## 6. `tests/test_auth_security.py` — New Security Regression Suite
- Added 6 tests verifying JWT signing/tamper rejection, expiration, logout revocation, wildcard/raw-secret rejection, `APP_ENV=production` blocking of `mock-login` & `dev_token_bps_3321`, and OAuth2 `state` CSRF rejection.
