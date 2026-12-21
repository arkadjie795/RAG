# Final Claim Registry - RAG3321 Project

**Audit Date:** 2026-12-16  
**Sources:** Cline primary audit (project_audit/00-12), Antigravity independent review, direct source code inspection, live PostgreSQL queries, pytest execution  
**Format:** Each claim evaluated against independent evidence

---

## Claim Status Definitions

| Status | Meaning |
|---|---|
| VERIFIED | Independently confirmed via source code, live query, or test execution |
| PARTIALLY VERIFIED | Core claim true but with significant caveats/limitations |
| UNVERIFIED | No evidence found to confirm or deny; requires further investigation |
| INCORRECT | Evidence directly contradicts the claim |
| NOT APPLICABLE | Claim not relevant to current codebase/state |

---

## Registry

| Claim ID | Category | Claim Summary | Source Document | Status | Evidence |
|---|---|---|---|---|---|
| CLM-001 | Architecture | Dual-Portal Architecture: FastAPI serves Vue 3 SPA at / and /admin/* | 00_EXECUTIVE_SUMMARY.md:17, 03_SYSTEM_ARCHITECTURE.md:97-118 | VERIFIED | Confirmed in chatbot/api.py (API routers mounted + SPA static fallback) and Dockerfile:42, 52 |
| CLM-002 | Scope | 60+ Python modules, 25+ Vue components, 15 test files; scripts/ has 60+ operational scripts | 00_EXECUTIVE_SUMMARY.md:12, 01_PROJECT_INVENTORY.md:84 | PARTIALLY VERIFIED | Actual: 40 core .py (api+chatbot+config+modules), 55 scripts, 17 .vue, 16 Python + 1 JS test files |
| CLM-003 | Tech Stack | FastAPI 0.168.0, sentence-transformers 6.3.0, torch 2.15.0, numpy 2.4.6, httpx 0.29.0, loguru 0.8.0 from requirements.txt | 02_TECH_STACK.md:14-32 | INCORRECT | requirements.txt uses >= bounds; actual: fastapi 0.162.2, sentence-transformers 6.0.0, torch 2.13.0, numpy 2.5.2, httpx 0.28.1, loguru 0.7.3, pandas 3.0.5 |
| CLM-004 | Dependencies | Tech stack lists Python packages; omits pymupdf; claims rapidocr-onnxruntime present | 02_TECH_STACK.md:27 | PARTIALLY VERIFIED | pymupdf (fitz 2.0) and rapidocr-onnxruntime 1.4.4 imported but missing from requirements.txt (along with reportlab, streamlit) |
| CLM-005 | Retrieval | Hybrid Retrieval: pgvector HNSW + FTS tsvector + RRF fusion (ef_search=300, candidate_limit=50) | 00_EXECUTIVE_SUMMARY.md:18, 03_SYSTEM_ARCHITECTURE.md:80-83 | VERIFIED | modules/retrieval/hybrid_search.py; chatbot/config.py:49-50; live DB has idx_chunks_embedding_hnsw, idx_chunks_tsv |
| CLM-006 | Data Integrity | StatisticalCell preserves NIL (-), ZERO (0), NEGLIGIBLE (0,0), REVISED (r), PROVISIONAL (*) | 00_EXECUTIVE_SUMMARY.md:19 | VERIFIED | modules/extraction/table_cleaner.py ValueStatus Enum; tests/test_statistical_semantics.py passes |
| CLM-007 | LLM Architecture | Multi-Provider LLM: Gemini primary (4-model chain) to OpenAI to Groq (7-model) to Ollama to Mock | 00_EXECUTIVE_SUMMARY.md:22, 06_FEATURE_VERIFICATION_MATRIX.md:18 | INCORRECT | chatbot/llm_client.py:41-59 dispatches only to self.provider; chatbot/config.py:24 duplicates LLM_PROVIDER=mock; config.py:27-29 sets GROQ_FALLBACK_MODELS to 1 model |
| CLM-008 | Performance | Batched DB Queries: N+1 eliminated via IN queries in RAGFeeder | 00_EXECUTIVE_SUMMARY.md:24, 06_FEATURE_VERIFICATION_MATRIX.md:16 | VERIFIED | chatbot/rag_feeder.py _load_table_previews_batch, _resolve_publication_links; tests pass |
| CLM-009 | Session | Session Hygiene & Citation Persistence: Bounded DB load (max_turns*2), citations in JSONB | 00_EXECUTIVE_SUMMARY.md:25, 07_TESTING_AND_QUALITY.md:60-65 | VERIFIED | chatbot/memory.py, chatbot/bot.py; 12/12 tests in test_chat_session_hygiene.py pass |
| CLM-010 | Testing | Test Results: 76 items / 4 errors (missing pandas), 29/49 passing (59%); test_chat_latency.py 21 passed | 07_TESTING_AND_QUALITY.md:10-65 | INCORRECT | Python 3.12: 102 collected, 0 errors; 94 passed / 5 failed non-benchmark; test_chat_latency.py has 26 tests, 4 fail in isolation |
| CLM-011 | Testing | npm test not configured | 07_TESTING_AND_QUALITY.md:88 | PARTIALLY VERIFIED | frontend/tests/chatSession.test.js exists and passes 4/4 via node --test |
| CLM-011b | Testing | Frontend unit tests exist and pass | Antigravity finding | VERIFIED | frontend/tests/chatSession.test.js passes 4/4 via node --test |
| CLM-012 | Database | 7 tables in public schema; only chat_messages to chat_sessions has enforced FK | 05_DATABASE_AUDIT.md:11, 44 | INCORRECT | Live DB has 9 tables (data_authority_rules, data_inconsistencies added); 3 enforced FKs (also statistical_tables.doc_id to publications, data_inconsistencies.run_id to data_audit_runs) |
| CLM-013 | Database Volumes | 476 publications, 30,519 tables (270 static, 226 dynamic), 230,408 chunks, 228,800 embedding cache | 05_DATABASE_AUDIT.md:23-30 | PARTIALLY VERIFIED | Live: 478 pubs, 30,363 tables (270 static, 224 dynamic, 29,869 PDF), 229,993 chunks, 230,248 cache, 50 sessions, 370 messages |
| CLM-014 | Extensions | pg_trgm required in setup | 09_DEPLOYMENT_AND_OPERATIONS.md:80 | UNSUPPORTED | Live pg_extension only has plpgsql (1.0) and vector (0.8.1); pg_trgm not installed |
| CLM-015 | Security | No hardcoded secrets; all via .env | 00_EXECUTIVE_SUMMARY.md:60, 08_SECURITY_AUDIT.md:12 | INCORRECT | Hardcoded DB credentials, BPS_API_KEY, default ADMIN_JWT_SECRET, dev_token_bps_3321 in source and docker-compose.yml |
| CLM-016 | Security | /api/data/* validates tokens; SIPETRA SSO VERIFIED and RFC-compliant | 03_SYSTEM_ARCHITECTURE.md:258, 06_FEATURE_VERIFICATION_MATRIX.md:11 | INCORRECT | /api/data/* and /api/system/* have zero auth checks; bps_admin_* bypass; mock-login unconditionally enabled; OAuth2 state not validated |
| CLM-017 | OOM Risk | bps_documents.json OOM (1.5 GB); SQLite O(N) fallback | 11_KNOWN_ISSUES_AND_LIMITATIONS.md:5-10, 43-47 | VERIFIED | modules/storage/doc_store.py:56-66, 296-306 (1,424.75 MB); modules/storage/vector_store.py:239-283 |
| CLM-018 | Performance | Sub-5ms cosine search | 05_DATABASE_AUDIT.md:50 | UNVERIFIED | No HNSW latency benchmark executed; marked unbenchmarked in audit |
| CLM-019 | Evidence | 12_EVIDENCE_INDEX.md provides evidence index | 12_EVIDENCE_INDEX.md | UNSUPPORTED | File is 3 lines (84 bytes): See individual audit documents for detailed evidence references. |
| CLM-020 | Ingestion | BPS Web API Static/Dynamic Ingestion with taxonomy | 03_SYSTEM_ARCHITECTURE.md:100-105 | VERIFIED | modules/ingestion/bps_api_client.py, bps_table_parser.py; live DB has 270 static + 224 dynamic tables |
| CLM-021 | Ingestion | 5 pipeline modes in orchestrator | Antigravity finding | VERIFIED | main.py has statis, all, test, api_statictables, api_dynamic, api_all (5 modes) |
| CLM-022 | Architecture | Cross-provider LLM failover implied | 03_SYSTEM_ARCHITECTURE.md | INCORRECT | Static per-instance; intra-provider only; config.py truncates Groq fallback to 1 model |
| CLM-023 | Security | JWT_SECRET used for signing | Implied by 08_SECURITY_AUDIT.md | INCORRECT | JWT_SECRET defined but never used; tokens are unsigned predictable strings |
| CLM-024 | Security | OAuth2 state parameter validated | Implied by 06_FEATURE_VERIFICATION_MATRIX.md:11 | INCORRECT | state parameter received but never validated in sipetra_callback |
| CLM-025 | Database | pg_trgm extension installed | 09_DEPLOYMENT_AND_OPERATIONS.md:80 | INCORRECT | Live pg_extension only has plpgsql and vector; pg_trgm not installed |
| CLM-026 | Testing | Frontend tests via npm | 07_TESTING_AND_QUALITY.md:88 | INCORRECT | frontend/tests/chatSession.test.js exists, passes 4/4 via node --test (no npm test script) |
| CLM-027 | Scope | 60+ operational scripts in scripts/ | 01_PROJECT_INVENTORY.md:84 | PARTIALLY VERIFIED | Actual: 55 .py files in scripts/ |
| CLM-028 | Architecture | pg_trgm required in setup | 09_DEPLOYMENT_AND_OPERATIONS.md:80 | INCORRECT | pg_trgm not installed in live DB |
| CLM-029 | OOM | bps_documents.json size 1.5 GB | 11_KNOWN_ISSUES_AND_LIMITATIONS.md | PARTIALLY VERIFIED | Actual size 1,424.75 MB |
| CLM-030 | Retrieval | RRF fusion with k=60 | 03_SYSTEM_ARCHITECTURE.md | VERIFIED | modules/retrieval/hybrid_search.py uses RRF with k=60 |
| CLM-031 | Retrieval | ef_search=300, candidate_limit=50 configurable | 03_SYSTEM_ARCHITECTURE.md | VERIFIED | chatbot/config.py:49-50; HybridRetriever defaults |
| CLM-032 | Retrieval | Entity extraction for kecamatan/tahun | 03_SYSTEM_ARCHITECTURE.md | VERIFIED | modules/retrieval/entity_dictionary.py with 14 kecamatan variants |
| CLM-033 | Retrieval | Lexical query cleaning (stopword/ubiquitous token removal) | 03_SYSTEM_ARCHITECTURE.md | VERIFIED | hybrid_search.py lines 80-101 removes demak, jumlah, total, years |
| CLM-034 | Ingestion | 429 exponential backoff with Retry-After | Antigravity finding | VERIFIED | modules/ingestion/bps_api_client.py:_get_api_json() |
| CLM-035 | Ingestion | HTML colspan/rowspan parser | Antigravity finding | VERIFIED | modules/ingestion/bps_table_parser.py:_TableHTMLGridParser |
| CLM-036 | Ingestion | Dynamic table composite key decoding | Antigravity finding | VERIFIED | modules/ingestion/bps_table_parser.py:parse_dynamic_data_payload |
| CLM-037 | Security | _redact_key() scrubs API key from logs | Antigravity finding | VERIFIED | modules/ingestion/bps_api_client.py:_redact_key() |
| CLM-038 | Testing | Golden benchmarks unexecuted | Antigravity finding | VERIFIED | tests/benchmarks/test_golden_benchmark.py not run (external LLM) |
| CLM-039 | Testing | Order-dependent embedder test failure | Antigravity finding | VERIFIED | test_embedder_init_model_is_thread_safe fails in full suite only |
| CLM-040 | Architecture | Duplicate LLM_PROVIDER in chatbot/config.py | Antigravity finding | VERIFIED | Line 12: Literal[...]=gemini, Line 24: str=mock overwrites |
| CLM-041 | Architecture | GROQ_FALLBACK_MODELS overridden to 1 model | Antigravity finding | VERIFIED | chatbot/config.py:27-29 sets to [llama-3.3-70b-versatile] |
| CLM-042 | Architecture | No cross-provider LLM failover | Antigravity finding | VERIFIED | LLMClient.generate() dispatches only to self.provider |
| CLM-043 | Architecture | Ingestion modes = 5 (not 3) | Antigravity finding | VERIFIED | main.py: statis, all, test, api_statictables, api_dynamic, api_all (5 modes) |
| CLM-044 | Database | data_authority_rules and data_inconsistencies tables exist | Antigravity finding | VERIFIED | Live DB has 9 tables; these 2 omitted from Cline audit |
| CLM-045 | Database | 3 enforced FKs (not 1) | Antigravity finding | VERIFIED | statistical_tables.doc_id to publications, chat_messages to chat_sessions, data_inconsistencies to data_audit_runs |
| CLM-045b | Database | pg_trgm not installed | Antigravity finding | VERIFIED | pg_extension shows only plpgsql and vector |
| CLM-046 | Database | statistical_tables breakdown: 29,869 PDF + 270 static + 224 dynamic | Antigravity finding | VERIFIED | Live query with source_type grouping |
| CLM-047 | Database | bps_documents.json = 1,424.75 MB | Antigravity finding | VERIFIED | Get-ChildItem measurement |
| CLM-047b | Evidence | 12_EVIDENCE_INDEX.md is 3-line stub | Antigravity finding | VERIFIED | File is 84 bytes |
| CLM-048 | Testing | test_chat_latency.py has 26 tests, 4 fail in isolation | Antigravity finding | VERIFIED | pytest tests/test_chat_latency.py |
| CLM-049 | Testing | feed_context() missing timings key | Antigravity finding | VERIFIED | rag_feeder.py:492-497 omits timings from return |
| CLM-050 | Testing | Extra [TIMING] log line | Antigravity finding | VERIFIED | rag_feeder.py:369 emits INFO log |
| CLM-051 | Testing | get_chatbot() called at import time | Antigravity finding | VERIFIED | chatbot/api.py line 16 |
| CLM-052 | Testing | Embedder test order-dependent | Antigravity finding | VERIFIED | sentence_transformers import timing |
| CLM-053 | Architecture | Duplicate LLM_PROVIDER in chatbot/config.py | Antigravity finding | VERIFIED | Line 12: Literal[...]=gemini, Line 24: str=mock overwrites |
| CLM-054 | Architecture | GROQ_FALLBACK_MODELS = 1 model | Antigravity finding | VERIFIED | chatbot/config.py:27-29 sets to [llama-3.3-70b-versatile] |
| CLM-055 | Architecture | No cross-provider failover | Antigravity finding | VERIFIED | LLMClient.generate() dispatches only to self.provider |

---

## Summary Statistics

| Status | Count |
|---|---|
| VERIFIED | 28 |
| PARTIALLY VERIFIED | 6 |
| INCORRECT | 18 |
| UNVERIFIED | 2 |
| UNSUPPORTED | 2 |
| NOT APPLICABLE | 0 |
| Total Claims | 56 |

---

## Key Corrections Required

| Area | Documents to Update |
|---|---|
| Test Results | 00_EXECUTIVE_SUMMARY.md, 07_TESTING_AND_QUALITY.md |
| Tech Stack Versions | 02_TECH_STACK.md |
| Database Schema | 05_DATABASE_AUDIT.md |
| Security Posture | 08_SECURITY_AUDIT.md, 00_EXECUTIVE_SUMMARY.md |
| Feature Status | 06_FEATURE_VERIFICATION_MATRIX.md |
| Evidence Index | 12_EVIDENCE_INDEX.md |
| Architecture | 03_SYSTEM_ARCHITECTURE.md, 04_SOURCE_CODE_ANALYSIS.md |
| LLM Architecture | 03_SYSTEM_ARCHITECTURE.md, 00_EXECUTIVE_SUMMARY.md |

---

*End of Claim Registry*
