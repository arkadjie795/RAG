# Final Test Report — Sahabat Data BPS Demak (RAG3321)

**Date:** 2026-12-19  
**Python Environment:** `py -3.12` (Python 3.12.10, `pytest`)  
**Node.js Environment:** `node --test`, `vite v8.3.6`

---

## 1. Summary Table

| Suite | Command | Total | Passed | Failed | Skipped | Excluded | Duration |
|---|---|---:|---:|---:|---:|---:|---|
| **Python Syntax & Imports** | `py -3.12 -m compileall -q chatbot api config modules tests` + core imports | - | All | 0 | 0 | 0 | ~2s |
| **Pytest Full Collection** | `py -3.12 -m pytest --collect-only -q -p no:cacheprovider` | 193 | 193 collected | 0 | 0 | 0 errors | 2.58s |
| **Offline / Mocked Python Suite** | `py -3.12 -m pytest tests/ --ignore=... -p no:cacheprovider -q` | 183 | **183** | **0** | 0 | 10 (6 files) | 74.06s |
| **Golden Dataset Structure** | `py -3.12 -m pytest tests/benchmarks/test_golden_benchmark.py -k test_golden_dataset_structure -p no:cacheprovider -q` | 3 | **1** | **0** | 0 | 2 deselected (live DB/LLM) | 0.60s |
| **Frontend Unit Tests** | `node --test frontend/tests/chatSession.test.js frontend/tests/auditApi.test.js` | 13 | **13** | **0** | 0 | 0 | 98.03ms |
| **Frontend Production Build** | `cd frontend && npm.cmd run build` | - | Built | 0 | - | - | 1.31s |

---

## 2. Exact Excluded / Not-Run Files (10 Tests Across 6 Files)

| File | Tests | Reason Not Run |
|---|---:|---|
| `tests/benchmarks/test_golden_benchmark.py` (2 live tests) | 2 | Requires live intranet PostgreSQL (`10.133.21.24:5433`) + live LLM API (`test_golden_dataset_structure` passed `1/1` offline). |
| `tests/test_chatbot_integration.py` | 2 | Requires live intranet PostgreSQL + LLM API. |
| `tests/test_hybrid_retrieval.py` | 2 | Requires live intranet PostgreSQL + pgvector. |
| `tests/test_postgres_connection.py` | 1 | Direct connection check to `10.133.21.24:5433` (timed out outside BPS intranet). |
| `tests/test_postgres_schema.py` | 1 | Requires live intranet PostgreSQL schema. |
| `tests/test_postgres_store.py` | 1 | Performs live CRUD writes against PostgreSQL. |
| **Total Excluded / Live-DB** | **10** (9 excluding `test_golden_dataset_structure`) | **Note:** `183` offline + `1` structure + `9` live-only = `193` unique collected Python tests. |

---

## 3. Telemetry Test Resolution Note
Previously, `tests/test_backend_api_routers.py::test_system_telemetry_endpoints` failed because it asserted `database_connected is True` directly against the unreachable intranet database. It has now been separated cleanly into `test_system_telemetry_endpoints_connected` (deterministic mock asserting `database_connected is True`, `pgvector.version == "0.8.1"`) and `test_system_telemetry_endpoints_disconnected` (deterministic mock asserting `"status": "degraded"`, `database_connected is False`), both passing without weakening any assertion.
