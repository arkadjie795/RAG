# Testing and Validation Guide

**Project:** Sahabat Data BPS Demak (RAG3321)  
**Last Verified:** 2026-12-19  
**Test Frameworks:** `pytest` (Python backend/pipeline) + Node.js built-in `node:test` (Frontend JS)

---

## 1. Testing Framework & Configuration

### Backend (`pytest.ini`)
```ini
[pytest]
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
norecursedirs = scripts database data_publikasi .venv node_modules frontend .pytest_cache
filterwarnings =
    ignore::DeprecationWarning
    ignore::UserWarning
```
- **Runner:** `py -3.12 -m pytest -p no:cacheprovider -q` (Python 3.12 environment contains all dependencies including `pdfplumber`; `-p no:cacheprovider` avoids Windows cache permission warnings).
- **Frontend:** `node --test frontend/tests/*.js` using Node.js native `node:test` and `node:assert/strict` (zero extra npm test dependencies).

---

## 2. Test Directory Structure

```text
├── pytest.ini
├── test_download_and_convert.py          # Root ad-hoc script (not in testpaths)
├── test_run.py                           # Root ad-hoc script (not in testpaths)
├── scripts/test_*.py                     # 10 manual/ad-hoc verification scripts (excluded by norecursedirs)
├── frontend/tests/
│   ├── auditApi.test.js                  # 7 unit tests for frontend/src/lib/api.js
│   └── chatSession.test.js               # 4 unit tests for frontend/src/lib/chatSession.js
└── tests/
    ├── benchmarks/
    │   └── test_golden_benchmark.py      # 3 golden RAG retrieval/answer benchmark tests
    ├── test_audit_detectors.py           # 10 unit tests for 4 consistency detectors
    ├── test_audit_router.py              # 11 FastAPI router tests for /api/audit/*
    ├── test_audit_runner.py              # 8 unit/concurrency tests for audit job runner
    ├── test_audit_store.py               # 10 unit tests for audit DDL, CRUD & authority rules
    ├── test_backend_api_routers.py       # 6 FastAPI router/endpoint tests
    ├── test_bps_api_tables.py            # 9 tests for BPS Web API client, parser & persistence
    ├── test_chat_latency.py              # 26 tests for timing instrumentation & lifespan warmup
    ├── test_chat_session_hygiene.py      # 4 tests for session isolation & cleanup
    ├── test_chatbot_integration.py       # 2 integration tests for BPSChatbot
    ├── test_data_viewer_human_readable.py# 19 tests for /api/data/* formatting & verification
    ├── test_embedder_cache.py            # 2 tests for SentenceTransformer caching & determinism
    ├── test_extraction.py                # 3 tests for TableCleaner & Indonesian numbers
    ├── test_hybrid_retrieval.py          # 2 tests for DemakEntityExtractor & RRF execution
    ├── test_pipeline_e2e.py              # 1 E2E test for JSONBuilder & DocumentStore
    ├── test_postgres_connection.py       # 1 live DB connectivity & pgvector check
    ├── test_postgres_schema.py           # 1 live DB schema check
    ├── test_postgres_store.py            # 1 live DB vector store CRUD/search check
    ├── test_rag_authority_override.py    # 10 tests for authority rule injection & prompt context
    ├── test_statistical_semantics.py     # 2 tests for BPS '-', '0', 'NA' symbol preservation
    ├── test_table_extraction_quality.py  # 20 tests for watermark stripping & header detection
    └── test_targeted_resync.py           # 12 tests for /api/ingestion/resync/{publication_id}
```

---

## 3. Complete Test File Inventory (22 Python + 2 JS Files)

### 3.1 Python Test Suite (`tests/` — 163 `test_*` functions)

| File | Lines | `test_*` | Category | Mocking | External Deps |
|---|---:|---:|---|---|---|
| `tests/benchmarks/test_golden_benchmark.py` | 71 | 3 | Benchmark | None | Live DB / RAG |
| `tests/test_audit_detectors.py` | 779 | 10 | Unit | None | Pure Python |
| `tests/test_audit_router.py` | 638 | 11 | Integration (API) | `unittest.mock` / `monkeypatch` | FastAPI `TestClient` |
| `tests/test_audit_runner.py` | 503 | 8 | Unit / Concurrency | `unittest.mock` | Pure Python |
| `tests/test_audit_store.py` | 926 | 10 | Unit | `unittest.mock` | Mocked `psycopg2` |
| `tests/test_backend_api_routers.py` | 93 | 6 | Integration (API) | FastAPI `TestClient` | App import |
| `tests/test_bps_api_tables.py` | 386 | 9 | Unit / Integration | `monkeypatch` | Mocked HTTP / DB |
| `tests/test_chat_latency.py` | 834 | 26 | Unit / Performance | `monkeypatch` | App / `RAGFeeder` |
| `tests/test_chat_session_hygiene.py` | 146 | 4 | Unit / Integration | `monkeypatch` | `SessionManager` |
| `tests/test_chatbot_integration.py` | 18 | 2 | Integration | None | `BPSChatbot` / DB |
| `tests/test_data_viewer_human_readable.py` | 613 | 19 | Integration (API) | `monkeypatch` | FastAPI `TestClient` |
| `tests/test_embedder_cache.py` | 25 | 2 | Unit | None | `torch`, `sentence-transformers` |
| `tests/test_extraction.py` | 67 | 3 | Unit | None | `pdfplumber`, `pandas` |
| `tests/test_hybrid_retrieval.py` | 22 | 2 | Integration | None | `HybridRetriever` / DB |
| `tests/test_pipeline_e2e.py` | 105 | 1 | E2E (Structuring) | None | Local `DocumentStore` |
| `tests/test_postgres_connection.py` | 8 | 1 | Live DB Smoke | None | PostgreSQL (`10.133.21.24:5433`) |
| `tests/test_postgres_schema.py` | 19 | 1 | Live DB Smoke | None | PostgreSQL |
| `tests/test_postgres_store.py` | 33 | 1 | Live DB CRUD | None | PostgreSQL (writes test row) |
| `tests/test_rag_authority_override.py` | 545 | 10 | Unit | `monkeypatch` | `chatbot.prompt_templates` |
| `tests/test_statistical_semantics.py` | 55 | 2 | Unit | None | `TableCleaner`, `pandas` |
| `tests/test_table_extraction_quality.py` | 882 | 20 | Unit | `monkeypatch` | `TableCleaner`, `TableExtractor` |
| `tests/test_targeted_resync.py` | 478 | 12 | Integration (API) | `monkeypatch` | FastAPI `TestClient` |

### 3.2 Frontend Test Suite (`frontend/tests/` — 11 tests)

| File | Tests | Target Module | Coverage |
|---|---:|---|---|
| `frontend/tests/chatSession.test.js` | 4 | `frontend/src/lib/chatSession.js` | `getOrCreatePublicSessionId`, `pub_` prefix, `randomUUID` fallback, `rotatePublicSessionId`, `clearPublicChatSession` |
| `frontend/tests/auditApi.test.js` | 7 | `frontend/src/lib/api.js` | `/api/audit/summary`, `/api/audit/findings`, `/api/audit/findings/{id}`, `/api/audit/run`, `/api/audit/run-status`, `PATCH /findings/{id}`, `/api/audit/authority-rules`, `/api/ingestion/resync/{id}` |

---

## 4. Test Execution Results & Reconciliation

### 4.1 Historical Claims vs. Actual State

| Source | Claim | Actual Verified Context |
|---|---|---|
| Early Cline Report | 81 tests across 9 files | Outdated snapshot before audit, resync, and data-viewer tests were added |
| `project_audit/15_FINAL_TEST_RESULTS.md` (2026-12-16) | 102 Python collected (0 errors); 94 passed, 5 failed (non-benchmark) + 4/4 JS passed | Accurate for 2026-12-16; all 5 Python failures were in `test_chat_latency.py` |
| **Current Verification (2026-12-19)** | **163 Python `test_*` defs (22 files) + 11 JS tests (2 files)** | **11/11 JS passed**; **65/65 passed** in 9 non-blocked offline Python files; **9 Python files blocked at collection** by unresolved git merge conflict in `chatbot/rag_feeder.py:947` |

### 4.2 Current Execution Evidence (2026-12-19)

1. **Frontend Unit Tests (`node --test frontend/tests/chatSession.test.js frontend/tests/auditApi.test.js`):**
   - **Result:** `11 passed, 0 failed` in `113.56ms`.
2. **Offline Non-Blocked Python Unit Tests (`py -3.12 -m pytest` on 9 files):**
   - Files: `test_audit_detectors.py`, `test_audit_runner.py`, `test_audit_store.py`, `test_bps_api_tables.py`, `test_extraction.py`, `test_statistical_semantics.py`, `test_table_extraction_quality.py`, `test_pipeline_e2e.py`, `test_embedder_cache.py`.
   - **Result:** `65 passed, 0 failed` in `59.34s`.
3. **Collection Errors (`py -3.12 -m pytest --collect-only -q -p no:cacheprovider`):**
   - **Result:** `70 tests collected, 9 errors` in `7.05s` (10 errors under Python 3.11 due to missing `pdfplumber`).
   - **Root Cause of all 9 errors:** `chatbot/__init__.py:16` imports `RAGFeeder` from `chatbot/rag_feeder.py`, which has an unresolved git merge conflict at lines 947–954 (`<<<<<<< Updated upstream` ... `=======` ... `>>>>>>> Stashed changes`), raising `SyntaxError: invalid syntax`.
   - **Blocked Files (10 total including `test_hybrid_retrieval.py`):** `test_golden_benchmark.py`, `test_audit_router.py`, `test_backend_api_routers.py`, `test_chat_latency.py`, `test_chat_session_hygiene.py`, `test_chatbot_integration.py`, `test_data_viewer_human_readable.py`, `test_hybrid_retrieval.py`, `test_rag_authority_override.py`, `test_targeted_resync.py`.
4. **Live Database Tests (`test_postgres_connection.py`, `test_postgres_schema.py`, `test_postgres_store.py`):**
   - **Not executed** in this audit because `10.133.21.24:5433` is unreachable (connection timeout) from the current host network, and `test_postgres_store.py` performs live CRUD writes.

---

## 5. Known Testing Limitations

1. **Unresolved Git Conflict in `chatbot/rag_feeder.py:947`:** Blocks all FastAPI router tests, chatbot integration tests, and hybrid retrieval tests until resolved.
2. **Environment Split (`py -3.11` vs `py -3.12`):** Default `python` on PATH (`3.11.9`) lacks `pdfplumber`; tests require `py -3.12` or a dedicated virtualenv with `requirements.txt` installed.
3. **Intranet Database Dependency:** `test_postgres_*`, `test_chatbot_integration.py`, and `test_golden_benchmark.py` require network access to `10.133.21.24:5433`.
4. **No CI/CD Pipeline:** No `.github/workflows/` or automated test gate exists; tests are run manually.
