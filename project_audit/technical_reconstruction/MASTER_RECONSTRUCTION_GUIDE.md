# Master Technical Reconstruction Guide — Sahabat Data BPS Demak (RAG3321)

**Organization:** BPS Kabupaten Demak (Region Code `3321`)  
**System:** Sahabat Data BPS — Hybrid Retrieval-Augmented Generation (RAG) Chatbot & Data Command Center  
**Package Version:** 2026-12-19 (Post-Takeover Forensic Audit & Completion)

---

## 1. Where to Start

This reconstruction package enables a developer to understand, maintain, troubleshoot, and rebuild **Sahabat Data BPS** from zero using verified evidence from the codebase.

- **New to the project?** Start with [00_RECONSTRUCTION_OVERVIEW.md](00_RECONSTRUCTION_OVERVIEW.md) and [04_SYSTEM_ARCHITECTURE.md](04_SYSTEM_ARCHITECTURE.md).
- **Rebuilding from an empty server?** Follow [14_REBUILD_FROM_ZERO.md](14_REBUILD_FROM_ZERO.md) and [13_DEPLOYMENT_AND_OPERATIONS.md](13_DEPLOYMENT_AND_OPERATIONS.md).
- **Debugging or fixing open blockers?** Check [15_UNRESOLVED_INFORMATION.md](15_UNRESOLVED_INFORMATION.md) and [12_TESTING_AND_VALIDATION.md](12_TESTING_AND_VALIDATION.md).

---

## 2. Complete Table of Contents

### Core Reconstruction Series (00–16)
1. [00_RECONSTRUCTION_OVERVIEW.md](00_RECONSTRUCTION_OVERVIEW.md) — Executive project summary & verified highlights
2. [01_COMPLETE_DIRECTORY_STRUCTURE.md](01_COMPLETE_DIRECTORY_STRUCTURE.md) — Full workspace directory tree & classification
3. [02_FILE_BY_FILE_DOCUMENTATION.md](02_FILE_BY_FILE_DOCUMENTATION.md) — Module-by-module file analysis
4. [03_TECHNOLOGY_AND_DEPENDENCY_MAP.md](03_TECHNOLOGY_AND_DEPENDENCY_MAP.md) — Python, Node.js, database & AI/ML stack
5. [04_SYSTEM_ARCHITECTURE.md](04_SYSTEM_ARCHITECTURE.md) — End-to-end architecture, data flows, storage, frontend & API map
6. [05_BACKEND_RECONSTRUCTION.md](05_BACKEND_RECONSTRUCTION.md) — FastAPI backend, routers, and service orchestration
7. [06_FRONTEND_RECONSTRUCTION.md](06_FRONTEND_RECONSTRUCTION.md) — Vue 3 + Vite + Tailwind dual-portal SPA
8. [07_DATABASE_RECONSTRUCTION.md](07_DATABASE_RECONSTRUCTION.md) — PostgreSQL 16 + pgvector 0.8.1 schema (9 tables, HNSW, GIN)
9. [08_DOCUMENT_INGESTION_RECONSTRUCTION.md](08_DOCUMENT_INGESTION_RECONSTRUCTION.md) — BPS scraping, Web API ingestion, PDF/table extraction & RapidOCR
10. [09_RAG_PIPELINE_RECONSTRUCTION.md](09_RAG_PIPELINE_RECONSTRUCTION.md) — 384-dim embeddings, 14-kecamatan entity extraction, Hybrid RRF (`k=60`, `ef_search=300`)
11. [10_LLM_AND_PROMPT_ENGINEERING.md](10_LLM_AND_PROMPT_ENGINEERING.md) — Multi-provider `LLMClient`, Gemini SSE streaming & prompt templates
12. [11_AUTHENTICATION_AND_SECURITY.md](11_AUTHENTICATION_AND_SECURITY.md) — SIPETRA OAuth2, bearer tokens, security findings & hardening
13. [12_TESTING_AND_VALIDATION.md](12_TESTING_AND_VALIDATION.md) — Pytest (22 files) & Node.js `node:test` (2 files) inventory & live results
14. [13_DEPLOYMENT_AND_OPERATIONS.md](13_DEPLOYMENT_AND_OPERATIONS.md) — Docker multi-stage build, local dev, env config, backup & operations
15. [14_REBUILD_FROM_ZERO.md](14_REBUILD_FROM_ZERO.md) — 24-stage actionable rebuild procedure
16. [15_UNRESOLVED_INFORMATION.md](15_UNRESOLVED_INFORMATION.md) — Open blockers, merge conflict (`rag_feeder.py:947`), and unverified items
17. [16_SOURCE_REFERENCE_INDEX.md](16_SOURCE_REFERENCE_INDEX.md) — Verified relative path index mapping every source file to its doc

### Audit, Verification & Handover Artifacts
- [CLINE_WORK_INVENTORY.md](CLINE_WORK_INVENTORY.md) — Takeover inventory of Cline's artifacts
- [CLINE_DOCUMENTATION_QUALITY_AUDIT.md](CLINE_DOCUMENTATION_QUALITY_AUDIT.md) — Independent quality audit (00–13)
- [PROJECT_METRICS_VERIFICATION.md](PROJECT_METRICS_VERIFICATION.md) — Verified technical metrics matrix
- [FINAL_DOCUMENTATION_VERIFICATION.md](FINAL_DOCUMENTATION_VERIFICATION.md) — Final deliverable completeness & audit report
- [FINAL_TECHNICAL_CONSISTENCY_AUDIT.md](FINAL_TECHNICAL_CONSISTENCY_AUDIT.md) — Cross-document consistency & link audit
- [RECONSTRUCTION_PROGRESS.md](RECONSTRUCTION_PROGRESS.md) — Execution progress tracker
- [ANTIGRAVITY_HANDOVER_STATE.md](ANTIGRAVITY_HANDOVER_STATE.md) — Session handover state

---

## 3. Architecture & Lifecycle Summary

- **Backend:** FastAPI (`chatbot/api.py` + 5 routers in `api/routers/`: `audit`, `auth`, `data_viewer`, `ingestion`, `system_telemetry` = 38 total routes).
- **Frontend:** Vue 3.5 + Vue Router 4 + Tailwind CSS 3 + Vite 8 serving Public Chat (`/`) and Admin Command Center (`/admin/*`).
- **Database:** PostgreSQL 16 + `pgvector` 0.8.1 with 9 tables (`publications`, `statistical_tables`, `vector_chunks`, `embedding_cache`, `chat_sessions`, `chat_messages`, `data_audit_runs`, `data_inconsistencies`, `data_authority_rules`), 478 publications, 30,363 tables, and 229,993 vector chunks (per 2026-12-16 live audit).
- **RAG Lifecycle:** `BPSPublicationScraper` / `BPSApiClient` → `pdfplumber` / `PyMuPDF` / `RapidOCR` → `TableCleaner` → `JSONBuilder` → `paraphrase-multilingual-MiniLM-L12-v2` (384-dim, MD5 cached) → `HybridRetriever` (HNSW `ef_search=300` + FTS GIN + RRF `k=60`) → `RAGFeeder` → `LLMClient` (Gemini SSE primary, OpenAI/Groq/Ollama/Mock fallbacks).
- **Security Posture:** Requires hardening before public exposure — unsigned `bps_{user}_{ts}` tokens, unguarded `/api/auth/mock-login`, unauthenticated `/api/data/*` & `/api/system/*`, and default secrets in `config/settings.py` & `docker-compose.yml`.
- **Critical Current Blocker (`UNR-01`):** `chatbot/rag_feeder.py:947-954` contains an unresolved git merge conflict (`<<<<<<< Updated upstream`), blocking FastAPI startup and 10 Python test files until resolved.

---

## 4. Final Reconstruction Checklist

- [x] All 17 numbered documents (`00`–`16`) present and substantive
- [x] `04_SYSTEM_ARCHITECTURE.md` repaired (sections C–E added, duplicate G removed)
- [x] `12_TESTING_AND_VALIDATION.md` rewritten from 4-byte stub
- [x] `13_DEPLOYMENT_AND_OPERATIONS.md` repaired from 22x loop corruption
- [x] Technical metrics verified against source code and prior live DB audit
- [x] Frontend unit tests verified live (`11/11` pass); non-blocked Python unit tests verified live (`65/65` pass)
- [ ] Resolve `chatbot/rag_feeder.py:947` git merge conflict before production deployment
- [ ] Harden auth/JWT signing and remove default credentials in `.env` before production deployment
