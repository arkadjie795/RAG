# 📋 MASTER MANIFEST: RAG BPS KABUPATEN DEMAK AUDIT EXPORT
**Project:** Sistem Basis Pengetahuan & AI Chatbot Statistik "Sahabat Data BPS" (`RAG3321`)  
**Export Timestamp:** 2026-11-16T03:23:44Z  
**Status:** **VERIFIED (All Archives <= 450 MB, 100% Integrity Passed)**  
**Total Archives Size:** **283.76 MB** (Strict Limit: 450 MB)

---

## 1. Archive Inventory & Integrity Verification

| Archive File Name | Files | Size (MB) | Integrity Check | SHA-256 Checksum |
| :--- | :---: | :---: | :---: | :--- |
| `01_SOURCE_BACKEND.zip` | 13 | **0.04 MB** | `PASSED (Integrity OK, 0 corrupt files)` | `8da4f28b6675bc85e950820d9bc2709d1f7c207fee4aebbee30e7190785734fb` |
| `02_SOURCE_FRONTEND.zip` | 22 | **0.1 MB** | `PASSED (Integrity OK, 0 corrupt files)` | `9ea05f316d55c95c7a0fe777a4a4cbe5129ebc048660c660ab09a9524633c13e` |
| `03_RAG_ENGINE.zip` | 33 | **0.06 MB** | `PASSED (Integrity OK, 0 corrupt files)` | `1c05b267b1bb26f799a0414762687a5322624105e9f70c8415d2916519dc481d` |
| `04_DATABASE_SCHEMA_AND_EVIDENCE.zip` | 13 | **1.43 MB** | `PASSED (Integrity OK, 0 corrupt files)` | `5e3871eaebf31a6bd238afe6bd0bc665d6c659be82bc3c9b1016ef1757a65004` |
| `05_DATASET_AND_DOCUMENTS.zip` | 246 | **281.5 MB** | `PASSED (Integrity OK, 0 corrupt files)` | `2ac0ff71196df1350b9acea6b123fcac74f3610289d3af645fbb5b626b2e6225` |
| `06_TESTS_AND_DOCUMENTATION.zip` | 56 | **0.38 MB** | `PASSED (Integrity OK, 0 corrupt files)` | `53d31a510409852d4faf686d0304eb042d4e70f9c1bad1fafabb3ff5bd91bde4` |
| `07_CONFIG_AND_DEPENDENCIES.zip` | 10 | **0.01 MB** | `PASSED (Integrity OK, 0 corrupt files)` | `f5d2540aa7dca4a8e94df3b1eeda73f31171a201ac83c0de947ec176f0b14d4c` |
| `08_ADDITIONAL_EVIDENCE.zip` | 20 | **0.25 MB** | `PASSED (Integrity OK, 0 corrupt files)` | `304b02f95dbed6814d49d4a48da6b0227cc2e1aed9c7bb55eab44ddb7a696406` |

---

## 2. Package Descriptions & Inter-Module Relationships

### 1. `01_SOURCE_BACKEND.zip`
- **Contents:** FastAPI routes (`api/routers/`), application schemas, database connection handlers (`config/`), and root runners (`main.py`, `app.py`).
- **Dependencies:** Relies on RAG Engine in `03_RAG_ENGINE.zip` and database schema in `04_DATABASE_SCHEMA_AND_EVIDENCE.zip`.
- **Target Location in Original Project:** `api/`, `config/`, root Python files.

### 2. `02_SOURCE_FRONTEND.zip`
- **Contents:** Vue 3 SPA source code (`frontend/src/`), views (`PublicChatView.vue`, `DataExplorerView.vue`, `IngestionHubView.vue`, `VectorObservabilityView.vue`, `SystemLogsView.vue`), router configuration, and production static build (`frontend/dist/`).
- **Dependencies:** Connects to FastAPI endpoints in `01_SOURCE_BACKEND.zip`. Rebuild requires `npm install` (dependencies in `frontend/package.json`).
- **Target Location in Original Project:** `frontend/`.

### 3. `03_RAG_ENGINE.zip`
- **Contents:** Master Chatbot orchestrator (`chatbot/bot.py`), Context synthesizer (`chatbot/rag_feeder.py`), HTTPX-based LLM gateway (`chatbot/llm_client.py`), and ETL modules (`modules/extraction/`, `modules/retrieval/`, `modules/storage/`, `modules/structuring/`, `modules/vectorization/`).
- **Dependencies:** Connects to PostgreSQL pgvector via `04_DATABASE_SCHEMA_AND_EVIDENCE.zip`.
- **Target Location in Original Project:** `chatbot/`, `modules/`.

### 4. `04_DATABASE_SCHEMA_AND_EVIDENCE.zip`
- **Contents:** Live PostgreSQL 15 DDL schema (`00_SCHEMA_FULL.sql`), extension info (`pgvector` v0.8.1), index definitions, sample records from `publications`, `statistical_tables`, and `vector_chunks`, SQLite registry databases (`bps_registry.db`, `tables_index.db`), and `DATABASE_STRUCTURE_REPORT.md`.
- **Target Location in Original Project:** `database/`, PostgreSQL 15 live database.

### 5. `05_DATASET_AND_DOCUMENTS.zip`
- **Contents:** Representative core official BPS Demak PDF publications (52 publications from 2026 and core demographic publications), sample extracted table JSONs, document JSONs, narrative JSONs, and complete master catalogs (`PDF_PUBLICATIONS_CATALOG.json` & CSV) listing all 586 publications with SHA-256 hashes.
- **Target Location in Original Project:** `data_publikasi/demak/`, `database/tables/`, `database/documents/`, `database/narratives/`.

### 6. `06_TESTS_AND_DOCUMENTATION.zip`
- **Contents:** 11 automated test suites (`tests/`), 24 test cases, golden benchmark dataset (`golden_dataset.json`), comprehensive audit documentation (`docs/audit/` 20 files, `docs/audit/verification/` 9 files), `LAPORAN_AUDIT_RAG_BPS_DEMAK.docx`, and `README.md`.
- **Target Location in Original Project:** `tests/`, `docs/`, `doc/`, root documentation.

### 7. `07_CONFIG_AND_DEPENDENCIES.zip`
- **Contents:** `Dockerfile`, `docker-compose.yml`, `requirements.txt`, deployment scripts (`deploy.sh`, `run_dashboard.bat`, `run_dashboard.sh`), `skills-lock.json`, and sanitized `.env.example`.
- **Target Location in Original Project:** Root configuration files.

### 8. `08_ADDITIONAL_EVIDENCE.zip`
- **Contents:** Runtime application logs (`logs/`), system telemetry snapshots, verification scripts in `scripts/`, and benchmarking logs.
- **Target Location in Original Project:** `logs/`, `scripts/`.

---

## 3. Summary of Excluded Data & Rationales
- **`database/chroma_store/` (4.17 GB):** Excluded per Rule 8 & 12. Legacy local vector store deprecated following total migration to PostgreSQL 15 + pgvector HNSW.
- **`database/bps_documents.json` (1.41 GB):** Monolithic redundant document dump; modular files provided.
- **`frontend/node_modules/` (123 MB):** Excluded per Rule 8. Can be cleanly regenerated via `npm install`.
- **Historical PDFs (2007-2023):** Cataloged with SHA-256 checksums in `PDF_PUBLICATIONS_CATALOG.json`. Core active publications (2024-2026) packaged in `05_DATASET_AND_DOCUMENTS.zip`.
- **`.env`:** Excluded per Rule 7. Sanitized template provided in `07_CONFIG_AND_DEPENDENCIES.zip`.
