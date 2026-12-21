# Phase 2 — Test & Validation Results

**Date:** 2026-12-19  
**Python Environment:** `py -3.12` (Python 3.12.10, `pytest`)  
**Node.js Environment:** `node --test` + `vite v8.3.6`

---

## 1. Pytest Collection (After Phase 2 Fixes)
- **Command:** `py -3.12 -m pytest --collect-only -q -p no:cacheprovider`
- **Result:** **163 tests collected in 2.51s, 0 collection errors** (before adding `test_auth_security.py`; 169 tests total after adding 6 tests in `test_auth_security.py`).

## 2. Offline / Mocked Full Python Suite Run
- **Command:** `py -3.12 -m pytest tests/ --ignore=tests/benchmarks --ignore=tests/test_postgres_connection.py --ignore=tests/test_postgres_schema.py --ignore=tests/test_postgres_store.py --ignore=tests/test_chatbot_integration.py --ignore=tests/test_hybrid_retrieval.py -p no:cacheprovider -q`
- **Result:** **152 passed, 1 failed in 99.52s**
- **Failure Detail:** `tests/test_backend_api_routers.py::test_system_telemetry_endpoints` failed at `assert h_data["database_connected"] is True` because PostgreSQL at `10.133.21.24:5433` timed out from the current non-intranet host.

## 3. Post-Security-Remediation Targeted Regression Run
- **Command:** `py -3.12 -m pytest tests/test_auth_security.py tests/test_audit_router.py tests/test_targeted_resync.py -p no:cacheprovider -q`
- **Result:** **29 passed, 0 failed in 23.57s**
  - `tests/test_auth_security.py`: 6 passed
  - `tests/test_audit_router.py`: 11 passed
  - `tests/test_targeted_resync.py`: 12 passed

## 4. Golden Benchmark Dataset Validation
- **Command:** `py -3.12 -m pytest tests/benchmarks/test_golden_benchmark.py -k test_golden_dataset_structure -p no:cacheprovider -q`
- **Result:** **1 passed, 2 deselected in 0.60s** (live DB/LLM benchmark tests `test_conversational_and_abstention_benchmark` and `test_statistical_retrieval_benchmark` require intranet PostgreSQL `10.133.21.24:5433`).

## 5. Frontend Unit Tests & Production Build
- **Unit Tests Command:** `node --test frontend/tests/chatSession.test.js frontend/tests/auditApi.test.js`
- **Result:** **11 passed, 0 failed in 94.33ms**
- **Build Command:** `cd frontend && npm.cmd run build`
- **Result:** **Succeeded in 2.39s** (`dist/index.html` 1.04 kB, CSS 37.76 kB, JS 301.22 kB).

## 6. Tests Not Executed (Intranet PostgreSQL Required)
- `tests/test_postgres_connection.py` (1 test)
- `tests/test_postgres_schema.py` (1 test)
- `tests/test_postgres_store.py` (1 test — performs live CRUD)
- `tests/test_chatbot_integration.py` (2 tests)
- `tests/test_hybrid_retrieval.py` (2 tests)
- `tests/benchmarks/test_golden_benchmark.py` (2 live RAG/LLM tests)
