# Final RAG Validation Report — Sahabat Data BPS Demak (RAG3321)

**Validation Date:** 2026-12-19  
**Scope:** End-to-end RAG pipeline audit (mocked/synthetic verification vs. intranet-dependent live verification).

---

## 1. Pipeline Stage Verification

| Stage | Module | Verification Method | Status |
|---|---|---|---|
| **1. Query Preprocessing & Entity Extraction** | `modules/retrieval/entity_dictionary.py`, `chatbot/bot.py` | Unit tests (`test_master_rag_and_llm_e2e.py`): all 14 Demak kecamatan (`DEMAK_KECAMATAN`), year extraction (`2010–2029`), follow-up resolution | **VERIFIED** |
| **2. Embedding Generation** | `modules/vectorization/embedder.py` | `test_embedder_cache.py` (2/2): 384-dim `paraphrase-multilingual-MiniLM-L12-v2`, deterministic output, in-memory fallback when PG cache unreachable | **VERIFIED** |
| **3. Hybrid Retrieval & RRF** | `modules/retrieval/hybrid_search.py` | SQL/RRF (`k=60.0`, `ef_search=300`) verified by inspection & mocked DB connection failure (`DatabaseUnavailableError`) + dense fallback preservation (`test_db_outage_and_llm.py`) | **PARTIALLY VERIFIED** (live pgvector requires intranet) |
| **4. Context Enrichment & Authority Override** | `chatbot/rag_feeder.py`, `chatbot/prompt_templates.py` | `test_rag_authority_override.py` (10/10) + `test_chat_latency.py` (26/26) + `test_master_rag_and_llm_e2e.py`: authoritative blocks prioritized, `timings` preserved | **VERIFIED** (mocked) |
| **5. LLM Generation & Failover** | `chatbot/llm_client.py`, `chatbot/config.py` | `test_db_outage_and_llm.py` + `test_master_rag_and_llm_e2e.py`: Gemini default, Groq `GROQ_MODEL` priority, HTTP `401/403/404/429/500`, timeout, invalid JSON, empty response, missing key explicit error | **VERIFIED** (mocked HTTP) |
| **6. Grounded Answer & Citations** | `chatbot/bot.py`, `chatbot/api.py`, `frontend/src/views/public/PublicChatView.vue` | Mocked E2E (`test_master_rag_and_llm_e2e.py`) passes all 10 scenarios (relevant, irrelevant, empty, conflicting, DB outage, prompt injection, session isolation) | **VERIFIED** (mocked) / **NOT VERIFIED** (live BPS DB) |

---

## 2. Explicit Scope Distinction (Honest Reporting)
- **Mocked E2E RAG (`test_master_rag_and_llm_e2e.py`):** **VERIFIED** (13/13 passed). Confirms code paths, prompt grounding, citation mapping, abstention on empty retrieval, zero fabrication on DB outage, and session isolation.
- **Live BPS Statistical Retrieval & Generation:** **NOT VERIFIED in this session** because PostgreSQL (`10.133.21.24:5433`) timed out outside the BPS Demak intranet. Live retrieval accuracy must be verified on-site with `tests/benchmarks/test_golden_benchmark.py`.
