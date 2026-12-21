# Project Metrics Verification Matrix

**Verification Date:** 2026-12-19  
**Verifier:** Antigravity  
**Evidence Sources:** Source code (`config/`, `chatbot/`, `modules/`, `api/`, `tests/`, `frontend/`), `project_audit/16_FINAL_DATABASE_VERIFICATION.md` (live DB audit 2026-12-16), `project_audit/15_FINAL_TEST_RESULTS.md` (2026-12-16), and live test execution on 2026-12-19.

---

## 1. Core Technical Metrics Matrix

| Metric | Previous Claim | Evidence Source | Verified Value | Verification Date | Status / Discrepancy Notes |
|---|---|---|---|---|---|
| **PostgreSQL Version** | `16` | `project_audit/16_FINAL_DATABASE_VERIFICATION.md:4` | `PostgreSQL 16` | 2026-12-16 (prior live); 2026-12-19 (timeout) | **VERIFIED (Historical Live)** — Live query to `10.133.21.24:5433` timed out on 2026-12-19 (intranet unreachable from current host). |
| **pgvector Version** | `0.8.1` | `16_FINAL_DATABASE_VERIFICATION.md:5`; `requirements.txt:35` | `0.8.1` (server); `>=0.2.5` (Python client) | 2026-12-16 | **VERIFIED (Historical Live)** — Confirmed via `pg_extension` in 2026-12-16 audit. |
| **Database Tables** | `9` | `16_FINAL_DATABASE_VERIFICATION.md:16-28` | `9` tables in `public` schema | 2026-12-16 | **VERIFIED** — `chat_messages`, `chat_sessions`, `data_audit_runs`, `data_authority_rules`, `data_inconsistencies`, `embedding_cache`, `publications`, `statistical_tables`, `vector_chunks`. |
| **Embedding Dimension** | `384` | `modules/vectorization/embedder.py:3`; `config/settings.py:62` | `384` (`paraphrase-multilingual-MiniLM-L12-v2`) | 2026-12-19 | **VERIFIED** — Matches `VECTOR(384)` column in `vector_chunks`. |
| **HNSW `ef_search`** | `300` | `chatbot/config.py:49`; `modules/retrieval/hybrid_search.py:159` | `300` (`HYBRID_EF_SEARCH: int = 300`) | 2026-12-19 | **VERIFIED** — Applied per-query via `SET LOCAL hnsw.ef_search = 300`. |
| **RRF `k`** | `60` | `modules/retrieval/hybrid_search.py:53,134-135` | `60.0` (`rrf_k: float = 60.0`) | 2026-12-19 | **VERIFIED** — Used in `1.0 / (rrf_k + rank)` fusion. |
| **Publications** | `478` | `16_FINAL_DATABASE_VERIFICATION.md:26,62` | `478` rows | 2026-12-16 | **VERIFIED (Historical Live)** — Earlier Cline estimate was `476`; live DB count was `478`. |
| **Statistical Tables** | `~30K` | `16_FINAL_DATABASE_VERIFICATION.md:27,89-90` | `30,363` rows | 2026-12-16 | **VERIFIED (Historical Live)** — 29,869 `pdf_extraction` + 270 `bps_api_statictable` + 224 `bps_api_dynamic`. |
| **Vector Chunks** | `~230K` | `16_FINAL_DATABASE_VERIFICATION.md:28,114` | `229,993` (`vector_chunks`); `230,248` (`embedding_cache`) | 2026-12-16 | **VERIFIED (Historical Live)** — Earlier Cline estimate was `230,408`. |
| **Kecamatan Count** | `14` | `modules/retrieval/entity_dictionary.py:78-79` | `14` official Demak kecamatan | 2026-12-19 | **VERIFIED** — Defined in `DEMAK_KECAMATAN` / `KECAMATAN_MAP`. |
| **API Endpoints** | `30` (approx) | `chatbot/api.py` + `api/routers/*.py` | `38` routes (`6` app + `32` router) | 2026-12-19 | **VERIFIED** — Includes 8 newer routes in `api/routers/audit.py` (`/api/audit/*`). |
| **Test Files & Cases** | `81` tests / `9` files; `94/99` pass | `tests/`, `frontend/tests/`, live runs 2026-12-19 | `22` Python test files + `2` JS test files (`11` JS tests) | 2026-12-19 | **VERIFIED (Reconciled)** — See Section 2 for exact breakdown and current `rag_feeder.py` merge-conflict blocker. |
| **LLM Providers** | Multiple + Gemini | `chatbot/config.py:12-34` | `5` (`gemini`, `openai`, `groq`, `ollama`, `mock`) | 2026-12-19 | **VERIFIED** — Note `LLM_PROVIDER` is declared twice in `chatbot/config.py` (L12 `"gemini"`, L24 `"mock"`). |
| **Missing `requirements.txt` deps** | `pandas` + others | `requirements.txt:24`, `Dockerfile` | `pandas>=2.2.1` **IS** in `requirements.txt`; `pymupdf`, `rapidocr-onnxruntime`, `reportlab`, `streamlit` are absent | 2026-12-19 | **CORRECTED** — Previous audit claim that `pandas` was missing from `requirements.txt` is false as of current `requirements.txt:24`. |

---

## 2. Test Suite Metric Reconciliation

| Era / Source | Python Test Files | JS Test Files | Collected / Executed | Result |
|---|---:|---:|---|---|
| Early Cline Report | 9 | 0 | 81 tests | Historical baseline |
| `15_FINAL_TEST_RESULTS.md` (2026-12-16) | 13 | 1 | 102 Python + 4 JS = 106 | 94 passed, 5 failed (Python non-benchmark); 4/4 JS passed |
| **Current State (2026-12-19)** | **22** | **2** | **11 JS passed (11/11)**; **70 Python collected** across 13 files + **9 files blocked** by `chatbot/rag_feeder.py:947` git conflict | **65/65 passed** in 9 non-blocked offline Python files (`py -3.12`); **11/11 passed** in JS (`node --test`) |
