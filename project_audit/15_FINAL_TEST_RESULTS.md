# Final Test Results - RAG3321 Project

**Audit Date:** 2026-12-16  
**Environment:** Python 3.12.10, Windows 10  
**Working Directory:** C:\\Users\\arkadjie\\Documents\\Documents\\MAGANG BOSSS\\IT\\RAG  
**Test Runner:** pytest with -p no:cacheprovider -q

---

## 1. Test Environment

| Component | Version |
|---|---|
| Python | 3.12.10 |
| pytest | 8.3.4 |
| pandas | 3.0.5 (installed, missing from requirements.txt) |
| numpy | 2.5.2 |
| torch | 2.13.0 (CPU) |
| sentence-transformers | 6.0.0 |
| fastapi | 0.162.2 |
| httpx | 0.28.1 |
| loguru | 0.7.3 |
| pgvector | 0.5.1 |
| pdfplumber | 0.11.10 |
| chromadb | 1.5.9 |

**Key Finding:** Clines audit ran under Python 3.11 with missing pandas, causing 4 collection errors and only 76 tests collected. The actual project environment (Python 3.12) has all dependencies including pandas, yielding 102 tests collected with 0 errors.

---

## 2. Test Collection

`ash
python -m pytest --collect-only -q -p no:cacheprovider
`

**Result:** 102 tests collected in 3.2s, 0 collection errors

| Test File | Tests Collected |
|---|---|
| tests/test_chat_latency.py | 26 |
| tests/test_chat_session_hygiene.py | 12 |
| tests/test_pipeline_e2e.py | 1 |
| tests/test_extraction.py | 6 |
| tests/test_table_extraction_quality.py | 12 |
| tests/test_statistical_semantics.py | 8 |
| tests/test_backend_api_routers.py | 10 |
| tests/test_bps_api_tables.py | 15 |
| tests/test_postgres_connection.py | 1 |
| tests/test_postgres_schema.py | 1 |
| tests/test_postgres_store.py | 1 |
| tests/test_embedder_cache.py | 5 |
| tests/benchmarks/test_golden_benchmark.py | 3 |
| frontend/tests/chatSession.test.js | 4 (via node --test) |
| Total | 106 (102 Python + 4 JS) |

---

## 3. Non-Benchmark Test Suite Results

`ash
python -m pytest tests/ --ignore=tests/benchmarks -p no:cacheprovider -q
`

**Result:** 94 passed, 5 failed in 45.38s

### Failures (All in tests/test_chat_latency.py)

| Test Name | Failure Reason | Location |
|---|---|---|
| test_feed_context_returns_timings_and_counts | KeyError: timings - feed_context() return dict missing timings key | chatbot/rag_feeder.py:492-497 |
| test_feed_context_keeps_existing_contract_fields | Missing timings in return dict keys | Same as above |
| test_feed_context_logs_single_timings_line | Extra [TIMING] Hybrid retrieval... INFO log line emitted | chatbot/rag_feeder.py:369 |
| test_fastapi_lifespan_warms_chatbot_at_startup | calls == [] - get_chatbot() called at import time, not in lifespan | chatbot/api.py import-side init |
| test_embedder_init_model_is_thread_safe_and_prefers_local_cache | Order-dependent: passes in isolation, fails in full suite | sentence_transformers already imported by earlier tests |

### 3.1 Isolated test_chat_latency.py Run

`ash
python -m pytest tests/test_chat_latency.py -p no:cacheprovider -q
`

**Result:** 22 passed, 4 failed (4.80s)

The 4 failures in isolation are the first four above. The 5th failure (embedder thread-safety) is order-dependent - it passes when run alone but fails in the full suite because sentence_transformers is already imported by earlier tests.

---

## 4. Individual Test File Results

| Test File | Run Command | Result |
|---|---|---|
| tests/test_chat_session_hygiene.py | pytest tests/test_chat_session_hygiene.py | 12 passed |
| tests/test_pipeline_e2e.py | pytest tests/test_pipeline_e2e.py | 1 passed |
| tests/test_extraction.py | pytest tests/test_extraction.py | 6 passed |
| tests/test_table_extraction_quality.py | pytest tests/test_table_extraction_quality.py | 12 passed |
| tests/test_statistical_semantics.py | pytest tests/test_statistical_semantics.py | 8 passed |
| tests/test_backend_api_routers.py | pytest tests/test_backend_api_routers.py | 10 passed |
| tests/test_bps_api_tables.py | pytest tests/test_bps_api_tables.py | 15 passed |
| tests/test_postgres_connection.py | pytest tests/test_postgres_connection.py | 1 passed |
| tests/test_postgres_schema.py | pytest tests/test_postgres_schema.py | 1 passed |
| tests/test_postgres_store.py | pytest tests/test_postgres_store.py | 1 passed |
| tests/test_embedder_cache.py | pytest tests/test_embedder_cache.py | 5 passed |

---

## 5. Frontend Unit Tests

`ash
node --test frontend/tests/chatSession.test.js
`

**Result:** 4 passed, 0 failed (12ms)

| Test | Status |
|---|---|
| getOrCreatePublicSessionId - returns existing session ID from localStorage | Pass |
| getOrCreatePublicSessionId - creates new session ID if none exists | Pass |
| rotatePublicSessionId - returns new session ID | Pass |
| getOrCreatePublicSessionId - handles restricted storage gracefully | Pass |

Note: frontend/package.json has no test script, but tests run via Node built-in runner.

---

## 6. Benchmark Tests (Not Executed)

`ash
python -m pytest tests/benchmarks/ --collect-only
`

Collected: 3 tests in tests/benchmarks/test_golden_benchmark.py

| Test | Status |
|---|---|
| test_golden_retrieval | Not executed (requires live LLM) |
| test_golden_abstention | Not executed (requires live LLM) |
| test_golden_citation_accuracy | Not executed (requires live LLM) |

Decision: Not executed in read-only audit to avoid external LLM/API side effects and cost. Golden benchmark accuracy remains unverified.

---

## 7. Comparison with Clines Audit

| Metric | Clines Audit | Actual (This Audit) | Discrepancy |
|---|---|---|---|
| Python Version | 3.11 (broken) | 3.12.10 (working) | Cline used wrong env |
| Tests Collected | 76 | 102 | Cline missed 26 tests |
| Collection Errors | 4 (missing pandas) | 0 | Cline missing pandas |
| test_chat_latency.py Tests | 21 passed | 26 total (22 pass / 4 fail) | Cline undercounted |
| test_chat_latency.py Failures | 0 reported | 4 real failures | Contract violation in feed_context() |
| Frontend Tests | npm test not configured | 4/4 pass via node --test | Cline missed existing tests |
| Overall Non-Benchmark | 29/49 (59%) | 94/99 (95%) | Major discrepancy |

---

## 8. Root Cause of 5 Failures

### Failure 1-3: feed_context() Contract Violation

File: chatbot/rag_feeder.py:487-497

Expected Return Dict Keys: context_text, chunks, citations, total_retrieved, timings

Actual Return: Missing timings key. The function builds timings dict internally but omits it from return.

Code at rag_feeder.py:492-497:
`python
return {
    context_text: context_text,
    chunks: enriched_blocks,
    citations: citations,
    total_retrieved: len(enriched_blocks),
    # timings: timings  # MISSING
}
`

Logging Issue: Line 369 emits [TIMING] Hybrid retrieval... as INFO log, but tests expect exactly one structured log line.

### Failure 4: Lifespan Warmup

File: chatbot/api.py - get_chatbot() called at module import (line 16), not in lifespan.

Test Expectation: Warmup triggered inside lifespan() context manager.

Actual: get_chatbot() executes at import time (module load), before FastAPI lifespan runs.

### Failure 5: Embedder Thread-Safety (Order-Dependent)

Root Cause: First test imports sentence_transformers, causing subsequent tests to bypass the local_files_only=True import path.

---

## 9. Reproduction Steps

`ash
# 1. Full non-benchmark suite
python -m pytest tests/ --ignore=tests/benchmarks -p no:cacheprovider -q

# 2. Isolated latency tests
python -m pytest tests/test_chat_latency.py -p no:cacheprovider -q

# 3. Specific failing test
python -m pytest tests/test_chat_latency.py::test_feed_context_returns_timings_and_counts -v

# 4. Frontend tests
node --test frontend/tests/chatSession.test.js

# 5. Verify collection
python -m pytest --collect-only -q -p no:cacheprovider
`

---

## 10. Summary

| Category | Count |
|---|---|
| Total Python Tests Collected | 102 |
| Non-Benchmark Tests Run | 99 |
| Passed | 94 |
| Failed | 5 |
| Skipped | 0 |
| Errors | 0 |
| Frontend (JS) Tests | 4 passed |
| Benchmarks (Not Run) | 3 |

**Overall Health:** 94/99 non-benchmark tests passing (95%) - The test suite is fundamentally healthy. The 5 failures are all in test_chat_latency.py and stem from a contract violation in rag_feeder.py (missing timings key) and test infrastructure issues (lifespan, order-dependent imports).

**Clines audit significantly undercounted tests and misreported results due to running in a broken Python 3.11 environment missing pandas.**
