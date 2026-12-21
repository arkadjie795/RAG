# Phase 4 — Test & Regression Results

**Date:** 2026-12-19  
**Python Environment:** `py -3.12` (Python 3.12.10, `pytest`)  
**Frontend Environment:** `node --test`, `vite v8.3.6`

---

## 1. Full Test Collection
- **Command:** `py -3.12 -m pytest --collect-only -q -p no:cacheprovider`
- **Result:** **179 tests collected across 24 Python files in 2.51s, 0 collection errors**.
  - Baseline 22 files: 163 tests
  - `tests/test_auth_security.py`: 10 tests
  - `tests/test_db_outage_and_llm.py`: 6 tests

## 2. Targeted Security & Outage/LLM Regression Suite
- **Command:** `py -3.12 -m pytest tests/test_auth_security.py tests/test_db_outage_and_llm.py -p no:cacheprovider -q`
- **Result:** **16 passed, 0 failed in 1.83s** (`test_auth_security.py`: 10/10, `test_db_outage_and_llm.py`: 6/6).

## 3. Full Offline / Mocked Python Suite
- **Command:** `py -3.12 -m pytest tests/ --ignore=tests/benchmarks --ignore=tests/test_postgres_connection.py --ignore=tests/test_postgres_schema.py --ignore=tests/test_postgres_store.py --ignore=tests/test_chatbot_integration.py --ignore=tests/test_hybrid_retrieval.py -p no:cacheprovider -q`
- **Excluded Files (6 files, 10 tests — require intranet PostgreSQL `10.133.21.24:5433` or live LLM):**
  1. `tests/benchmarks/test_golden_benchmark.py` (3)
  2. `tests/test_chatbot_integration.py` (2)
  3. `tests/test_hybrid_retrieval.py` (2)
  4. `tests/test_postgres_connection.py` (1)
  5. `tests/test_postgres_schema.py` (1)
  6. `tests/test_postgres_store.py` (1)
- **Result:** **168 passed, 1 failed in 101.26s**.
- **Failure Detail:** `tests/test_backend_api_routers.py::test_system_telemetry_endpoints` asserted `h_data["database_connected"] is True` (unreachable intranet PostgreSQL `10.133.21.24:5433`; `/api/system/health` returned `200` with `"status": "degraded"`).

## 4. Frontend Unit Tests & Production Build
- **Unit Tests Command:** `node --test frontend/tests/chatSession.test.js frontend/tests/auditApi.test.js`
- **Result:** **12 passed, 0 failed in 95.16ms** (`chatSession.test.js`: 4/4, `auditApi.test.js`: 8/8 including SSE error event handling).
- **Production Build Command:** `cd frontend && npm.cmd run build`
- **Result:** **Succeeded in 1.32s** (`1,763` modules transformed; `dist/index.html` 1.04 kB, CSS 37.76 kB, JS 301.36 kB).
