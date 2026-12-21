# Final Security Findings - RAG3321 Project

**Audit Date:** 2026-12-16  
**Scope:** Source code, configuration files, Docker definitions, live database  
**Method:** Static analysis, configuration review, live endpoint testing  
**Note:** All secret values redacted; only locations and patterns documented

---

## 1. Critical Findings

### SEC-01: Hardcoded Authentication Bypass Tokens
**Severity:** CRITICAL  
**Location:** api/routers/ingestion.py:25  
**Code Pattern:**
`python
if user or token in ( dev_token_bps_3321, JWT_SECRET) or token.startswith(bps_admin_):
`
**Impact:** Any caller sending Authorization: Bearer bps_admin_x or the hardcoded dev_token_bps_3321 or default JWT_SECRET gains full admin ingestion access.
**Evidence:** Direct source inspection; token format is predictable string prefix.
**Mitigation:** Remove hardcoded tokens; implement proper JWT validation with expiry; use secrets manager.

### SEC-02: Unconditionally Enabled Mock Login
**Severity:** CRITICAL  
**Location:** api/routers/auth.py:68-86 (mock_login endpoint)  
**Finding:** Endpoint has no guards; create_token() generates predictable tokens. No ENV=dev or feature flag restricts this in production.
**Impact:** Any unauthenticated user can mint a valid admin token at any time by POSTing to /api/auth/mock-login.
**Mitigation:** Guard with if os.getenv(ENV) == dev; remove in production builds.

### SEC-03: Unsigned Predictable Bearer Tokens
**Severity:** HIGH  
**Location:** api/routers/auth.py:17, 35-42  
**Finding:** JWT_SECRET is defined with hardcoded default but NEVER used to sign/verify tokens. Tokens are predictable strings: bps_{username}_{unix_timestamp}. No cryptographic signature, no expiry, no revocation mechanism.
**Evidence:** verify_token() only checks _ACTIVE_SESSIONS dict; no signature verification.
**Mitigation:** Use proper JWT library (PyJWT); sign with secret; add exp claim; implement refresh tokens.

### SEC-04: Unauthenticated /api/data/* and /api/system/* Endpoints
**Severity:** HIGH  
**Finding:** Neither router imports verify_token, Header, or Depends for authentication. All endpoints publicly accessible:
- /api/data/publications - publication metadata, file paths, checksums
- /api/data/tables - statistical tables with raw data
- /api/data/publication/{id}/pdf - PDF streaming
- /api/data/table/{id}/export - CSV export
- /api/data/bps-tables/* - BPS API tables with taxonomy
- /api/system/health - DB connection details
- /api/system/vector-stats - vector index stats
- /api/system/test-search - vector search playground
- /api/system/logs - live application logs
**Evidence:** No Authorization header checks; no Depends(check_auth) in route definitions.
**Mitigation:** Add authentication middleware or route-level guards; require valid admin token.

### SEC-05: Hardcoded Credentials and API Keys in Source and Compose
**Severity:** HIGH  
**Locations:**
- config/settings.py:15-16 - DB_USERNAME, DB_PASSWORD defaults
- config/settings.py:42 - BPS_API_KEY fallback
- docker-compose.yml:23-24 - DB_PASSWORD, DB_USERNAME
- docker-compose.yml:36 - ADMIN_JWT_SECRET default
- api/routers/auth.py:17 - JWT_SECRET default
- modules/ingestion/bps_api_client.py:30 - BPS_API_KEY fallback
- api/routers/ingestion.py:25 - dev_token_bps_3321 hardcoded
**Impact:** Source code contains production-grade defaults; .env overrides work but secrets committed to git history if .env accidentally committed. Docker Compose hardcodes secrets in plain text.
**Mitigation:** Remove all defaults from source; require .env at runtime; use Docker secrets or external secrets manager.

### SEC-06: OAuth2 CSRF - Unvalidated state Parameter
**Severity:** MEDIUM  
**Location:** api/routers/auth.py:95, 116-174  
**Finding:** state parameter received but NEVER validated in sipetra_callback. Token passed in redirect URL query string (exposed in browser history, logs, referrer headers).
**Evidence:** state parameter received but never compared to stored value.
**Mitigation:** Store state in session/cookie; validate on callback; use PKCE; avoid tokens in URL.

### SEC-07: No Rate Limiting on Public Endpoints
**Severity:** MEDIUM  
**Endpoints Affected:** /api/chat/stream, /api/chat, /api/auth/mock-login, /api/auth/sipetra/redirect, /api/auth/sipetra/callback
**Impact:** DoS via token generation, streaming abuse, or credential stuffing.
**Evidence:** No slowapi, fastapi-limiter, or custom middleware for rate limiting.
**Mitigation:** Add rate limiting middleware (e.g., slowapi with Redis); per-IP and per-session limits.

### SEC-08: No Database Connection Pooling
**Severity:** MEDIUM (Operational)  
**Location:** config/database.py:13-49  
**Finding:** New psycopg2.connect() per call; no connection reuse.
**Impact:** Connection overhead under load; potential connection exhaustion.
**Mitigation:** Use psycopg2.pool.ThreadedConnectionPool or asyncpg with connection pooling.

### SEC-09: Token in Redirect URL
**Severity:** MEDIUM  
**Location:** api/routers/auth.py:173  
**Finding:** Bearer token exposed in browser history, server logs, referrer headers.
**Mitigation:** Use secure HTTP-only cookie for token delivery; avoid query string tokens.

### SEC-10: Prompt Injection Risk
**Severity:** LOW (Architectural)  
**Location:** chatbot/prompt_templates.py - user query directly interpolated into prompt
**Impact:** User input directly interpolated without sanitization; relies on LLM instruction following.
**Mitigation:** Input validation/sanitization; structured prompt templates with clear delimiters; consider guardrails.

---

## 2. Summary by Severity

| Severity | Count | Findings |
|---|---|---|
| CRITICAL | 2 | SEC-01 (auth bypass), SEC-02 (mock login) |
| HIGH | 2 | SEC-03 (unsigned tokens), SEC-04 (unauthenticated endpoints) |
| MEDIUM | 5 | SEC-05 (hardcoded creds), SEC-06 (OAuth CSRF), SEC-07 (rate limiting), SEC-08 (no pooling), SEC-09 (token in URL) |
| LOW | 1 | SEC-10 (prompt injection) |

---

## 3. Remediation Priority

| Priority | Action |
|---|---|
| P0 | Remove hardcoded auth bypass tokens (dev_token_bps_3321, bps_admin_*) |
| P0 | Disable /api/auth/mock-login in production (env guard) |
| P0 | Implement proper JWT signing/verification with expiry |
| P0 | Add authentication guards to /api/data/* and /api/system/* |
| P1 | Remove all hardcoded credential defaults from source code |
| P1 | Implement OAuth2 state validation + PKCE |
| P1 | Add rate limiting middleware |
| P1 | Add database connection pooling |
| P2 | Move token delivery from URL to secure HTTP-only cookie |
| P2 | Add input sanitization for LLM prompts |
| P2 | Configure secrets manager (Docker secrets / Vault / AWS Secrets Manager) |

---

## 3. Compliance Notes

| Standard | Status | Notes |
|---|---|---|
| OWASP Top 10 2021 | Partial | Broken Access Control (SEC-01,04), Cryptographic Failures (SEC-03), Injection (SEC-10), Security Misconfiguration (SEC-05,07) |
| NIST 800-53 | Partial | AC-3 (Access Control), IA-2 (Auth), SC-8 (Crypto), SI-10 (Input Validation) |
| ISO 27001 Annex A | Partial | A.9 (Access Control), A.10 (Crypto), A.12 (Ops Security), A.14 (Dev Security) |

---

## 4. Verification Commands

`ash
# 1. Check for hardcoded secrets in source
grep -r dev_token_bps_3321 --include=*.py .
grep -r bps_admin_ --include=*.py .
grep -r supersecret_jwt --include=*.py .

# 2. Verify auth guards on data endpoints
grep -r verify_token api/routers/data_viewer.py api/routers/system_telemetry.py
grep -r Authorization api/routers/data_viewer.py api/routers/system_telemetry.py
grep -r Depends.*auth api/routers/data_viewer.py api/routers/system_telemetry.py

# 3. Check for rate limiting
grep -r slowapi --include=*.py .
grep -r RateLimiter --include=*.py .
grep -r rate.limit --include=*.py .

# 4. Verify JWT usage
grep -r jwt --include=*.py chatbot/ api/routers/auth.py
grep -r PyJWT --include=*.py chatbot/ api/routers/auth.py
grep -r encode --include=*.py chatbot/ api/routers/auth.py
grep -r decode --include=*.py chatbot/ api/routers/auth.py

# 5. Check Docker Compose for secrets
grep -A2 -B2 PASSWORD docker-compose.yml
grep -A2 -B2 SECRET docker-compose.yml
grep -A2 -B2 KEY docker-compose.yml
`

---

*End of Security Findings - All secret values redacted per policy*
