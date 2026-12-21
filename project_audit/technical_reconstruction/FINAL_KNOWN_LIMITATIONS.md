# Final Known Limitations — Sahabat Data BPS Demak (RAG3321)

**Last Updated:** 2026-12-19

1. **Intranet Database Dependency:** Production PostgreSQL (`10.133.21.24:5433`) is only reachable inside the BPS Kabupaten Demak intranet/VPN; live DB & RAG benchmark tests could not run from the external audit host.
2. **Offline DB Latency Penalty (~10s per DB attempt):** When `10.133.21.24:5433` is unreachable, `Embedder` cache lookup/save and `ChatSession` DB load each wait up to `DB_TIMEOUT` (`10s` / `3s`) before falling back to in-memory cache and reaching `HybridRetriever.search()` (`503`).
3. **Single-Worker In-Memory Auth State:** `_ACTIVE_SESSIONS`, `_REVOKED_JTIS`, `_OAUTH_STATES` (`api/routers/auth.py`), and `job_manager` / `audit_job_state` are process-local and do not share state across multiple Uvicorn workers.
4. **SIPETRA SSO Live Handshake Untested:** OAuth2 callback against `https://bpsdemak.com` could not be tested offline without production SIPETRA credentials.
5. **Groq Model Access Dependent on Key Tier:** Local `.env` Groq key returned `404` on `llama-3.3-70b-versatile`; `LLMClient` now tries `GROQ_MODEL` (`llama-3.1-8b-instant`) first, while `GEMINI_API_KEY` (`LLM_PROVIDER=gemini`) remains the recommended default.
6. **Public BPS Artifact Endpoints:** `/api/data/publication/{doc_id}/pdf` and `/api/data/table/{table_id}/export` remain unauthenticated so public chat citations and `<a :href>` links function directly.
7. **No Automated Rate Limiting or CI/CD:** Rate limiting should be added at Nginx/reverse proxy before public-internet exposure.
8. **Docker CLI Unavailable Locally:** `Dockerfile` and `docker-compose.yml` were audited by inspection, while live `docker compose build` requires a Docker-enabled host.
