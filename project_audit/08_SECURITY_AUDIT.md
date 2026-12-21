# Security Audit

## Secret Management
| Aspect | Status | Evidence |
|--------|--------|----------|
| Environment variables | SECURE | All secrets in .env (gitignored); .env.example has placeholders only |
| API Keys | SECURE | GEMINI_API_KEY, OPENAI_API_KEY, GROQ_API_KEY, BPS_API_KEY loaded via Pydantic Settings |
| Database credentials | SECURE | DB_PASSWORD in .env; not in source code |
| SIPETRA OAuth2 | SECURE | SIPETRA_CLIENT_SECRET in .env; not in source |
| JWT Secret | SECURE | ADMIN_JWT_SECRET in .env; fallback only for dev |
| Logging redaction | SECURE | bps_api_client.py:_redact_key() scrubs API key from logs/exceptions |
| No hardcoded secrets | VERIFIED | Grep confirms no API keys, passwords, tokens in source |

## Authentication & Authorization

### Public Chat
- No authentication required (by design for public portal)
- Session isolation: Per-browser session_id via localStorage (frontend/src/lib/chatSession.js)
- Session cleanup: DELETE /api/session/{id} on Reset button

### Admin Portal
| Mechanism | Implementation | Status |
|-----------|----------------|--------|
| Mock Login | POST /api/auth/mock-login simple token bps_{user}_{timestamp} | Dev only |
| SIPETRA SSO (OAuth2) | RFC 6749 compliant: /authorize to /oauth/token (form-urlencoded) to /api/user | Production |
| Token Storage | In-memory _ACTIVE_SESSIONS dict (dev) | Not persistent |
| Protected Routes | check_ingestion_auth() validates Authorization: Bearer <token> header | OK |
| CORS | Whitelist: localhost:5173, localhost:8000, 10.133.21.24, demakkab.bps.go.id | OK |

## Input Validation & Injection Prevention

### SQL Injection
| Vector | Protection | Evidence |
|--------|------------|----------|
| Query parameters | Parameterized queries (%s placeholders) | All cur.execute(sql, params) throughout |
| Dynamic SQL | No string interpolation in user-facing queries | psycopg2 placeholders used throughout |
| Table/column names | Not user-controlled | Static SQL with f-string only for LIMIT values (validated ints) |

### XSS / HTML Injection
| Vector | Protection | Evidence |
|--------|------------|----------|
| Frontend rendering | Vue 3 auto-escapes {{ }} bindings | PublicChatView.vue uses {{ msg.content }} |
| User content in HTML | No v-html with user data | Verified in all .vue files |
| API responses | JSON only - no HTML | All endpoints return application/json |

### Path Traversal
| Vector | Protection | Evidence |
|--------|------------|----------|
| PDF serving | resolve_safe_publication_pdf_path() validates against allowed roots | data_viewer.py:572-626 |
| File uploads | No file upload endpoints in current API | Only PDF download from trusted BPS API |

## CORS & Network Security
| Setting | Value |
|---------|-------|
| Allowed Origins | localhost:5173, localhost:8000, 127.0.0.1:5173, 127.0.0.1:8000, 10.133.21.24, 10.133.21.24:8000, 10.133.21.24:5173, demakkab.bps.go.id |
| Credentials | allow_credentials=True |
| Methods | GET, POST, PUT, DELETE, OPTIONS |
| Headers | * |

## Error Handling & Information Disclosure
| Aspect | Implementation | Status |
|--------|----------------|--------|
| Exception logging | Loguru with structured context; API keys redacted | loguru throughout; _redact_key() |
| Client error responses | Generic messages; no stack traces | frontend/src/lib/api.js catches errorBody.detail |
| Debug endpoints | None in production | No /debug routes |
| Health check | /api/health returns minimal status | chatbot/api.py:192-194 |

## Dependency Security
| Check | Status | Notes |
|-------|--------|-------|
| pip-audit / safety | Not run | No automated dependency scanning |
| Known vulnerabilities | Unknown | Requires pip-audit or snyk |
| Outdated packages | Some | torch 2.15.0 (current), sentence-transformers 6.3.0 (current), fastapi 0.168.0 (current) |

## Data Exposure Risks
| Risk | Mitigation | Status |
|------|------------|--------|
| PII in chat logs | No PII collected (public statistics only) | OK |
| Database credentials in logs | Redacted via _redact_key() | OK |
| API keys in error responses | Caught and sanitized | OK |
| Session tokens in URLs | Tokens in localStorage, not URLs (except SIPETRA redirect) | SIPETRA redirect includes token in URL |
| PDF content exposure | Served inline with Content-Disposition: inline; path validated | OK |

## SIPETRA OAuth2 Specifics
| Aspect | Implementation | RFC Compliance |
|--------|----------------|----------------|
| Authorization endpoint | GET /api/auth/sipetra/redirect to bpsdemak.com/oauth/authorize | OK |
| Token exchange | POST /oauth/token with application/x-www-form-urlencoded | OK RFC 6749 |
| Client auth | client_id + client_secret in body | OK |
| Redirect URI | http://localhost:8000/api/auth/sipetra/callback (configurable) | OK |
| State parameter | Generated per-request (state_{timestamp}) | OK |
| Scope | identity_pegawai:read employee:read contact:read roles:read | OK |
| Profile fetch | GET /api/user with Bearer token | OK |
| Frontend redirect | Relative /admin/ingestion?token=... (works on any host) | OK |

## Security Headers
| Header | Value | Source |
|--------|-------|--------|
| X-Content-Type-Options | nosniff | Starlette default |
| X-Frame-Options | deny | Starlette default |
| Referrer-Policy | same-origin | Starlette default |
| SSE headers | Cache-Control: no-cache, Connection: keep-alive, X-Accel-Buffering: no | chatbot/api.py:178-183 |

## Recommendations
1. Run pip-audit in CI to detect vulnerable dependencies
2. Implement JWT with expiry for admin sessions (replace in-memory dict)
3. Add rate limiting on /api/chat/stream and /api/auth/* endpoints
4. Implement CSP headers for frontend
5. Add automated security scanning (Snyk/Dependabot) to CI
6. Rotate ADMIN_JWT_SECRET periodically
7. Audit SIPETRA redirect URL for open redirect risk (currently fixed to /admin/ingestion)
