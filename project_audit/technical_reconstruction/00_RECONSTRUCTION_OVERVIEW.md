# Technical Reconstruction Overview

**Project:** RAG BPS Demak – Sahabat Data BPS  
**Reconstruction Date:** 2026-12-16  
**Source Workspace:** `C:\Users\arkadjie\Documents\Documents\MAGANG BOSSS\IT\RAG`

---

## Project Summary

**RAG3321 – Sahabat Data BPS Kabupaten Demak** is a dual-portal Retrieval-Augmented Generation (RAG) system serving:

1. **Public Portal** (`/`, `/chat`) – "Sahabat Data BPS" – AI chatbot for statistical queries
2. **Admin Portal** (`/admin/*`) – "BPS Demak Command Center" – Data ingestion, exploration, and observability

The system ingests official BPS publications (PDFs and Web API tables), extracts statistical tables and narrative text, generates vector embeddings, and provides hybrid retrieval (dense + lexical) with LLM-powered answer synthesis.

---

## Architecture Highlights

| Component | Technology | Purpose |
|-----------|------------|---------|
| **Backend** | FastAPI (Python 3.12) | API server, SSE streaming, SPA serving |
| **Frontend** | Vue 3 + Vite + Tailwind | Dual-portal SPA (Public + Admin) |
| **Database** | PostgreSQL 16 + pgvector 0.8.1 | Primary vector store, metadata, chat sessions |
| **Vector Search** | HNSW (cosine) + FTS (tsvector) + RRF | Hybrid retrieval |
| **Embeddings** | sentence-transformers `paraphrase-multilingual-MiniLM-L12-v2` (384-dim) | Dense vectors |
| **LLM Providers** | Gemini (primary), OpenAI, Groq, Ollama, Mock | Answer generation |
| **PDF Extraction** | pdfplumber + RapidOCR fallback | Table & text extraction |
| **BPS Integration** | Official Web API (webapi.bps.go.id, Domain 3321) | Publications, static & dynamic tables |
| **Auth** | SIPETRA SSO (OAuth2) + Mock login | Admin authentication |
| **Deployment** | Docker multi-stage (Node 20 + Python 3.11-slim) | Single-port serving |

---

## Key Data Volumes (Verified Live - 2026-12-16)

| Entity | Count |
|--------|-------|
| Publications (PostgreSQL) | 478 |
| Statistical Tables | 30,363 (29,869 PDF + 270 static + 224 dynamic) |
| Vector Chunks | 229,993 |
| Embedding Cache | 230,248 entries |
| Chat Sessions | 50 |
| Chat Messages | 370 |
| Local PDFs | 586 files (~2.7 GB) |
| Granular JSONs | 580 docs, 31,020 tables, 187,809 narratives |

---

## System Status (Reconciled Audit)

| Area | Status | Notes |
|------|--------|-------|
| Core RAG Pipeline | ✅ VERIFIED | End-to-end functional |
| Hybrid Retrieval | ✅ VERIFIED | HNSW + FTS + RRF |
| Statistical Integrity | ✅ VERIFIED | NIL/ZERO/REVISED/PROVISIONAL preserved |
| LLM Multi-Provider | ⚠️ PARTIAL | No cross-provider failover; config bugs |
| PDF Extraction | ✅ VERIFIED | Quality varies; OCR fallback |
| Admin Auth | ❌ BROKEN | Bypass tokens, unsigned tokens, no guards on /api/data/* |
| Test Suite | ✅ 94/99 pass | 5 failures in feed_context contract |
| Docker Build | ⚠️ PARTIAL | Missing OCR deps in requirements.txt |
| Evidence Index | ❌ STUB | 84-byte placeholder |

---

## Critical Issues to Fix Before Reconstruction

1. **Security (P0):** Remove hardcoded auth bypass tokens (`dev_token_bps_3321`, `bps_admin_*`)
2. **Security (P0):** Implement proper JWT signing/verification with expiry
3. **Security (P0):** Add auth guards to `/api/data/*` and `/api/system/*`
4. **Security (P0):** Remove hardcoded secrets from source & docker-compose.yml
5. **Config (P1):** Fix duplicate `LLM_PROVIDER` in `chatbot/config.py` (line 24 overwrites line 12)
6. **Config (P1):** Fix `GROQ_FALLBACK_MODELS` truncated to 1 model
7. **LLM (P1):** Implement cross-provider fallback chain
8. **RAG (P1):** Fix `feed_context()` missing `timings` key in return dict
9. **RAG (P1):** Fix `get_chatbot()` called at import time instead of in lifespan
10. **Deps (P1):** Add missing deps: `pymupdf`, `rapidocr-onnxruntime`, `reportlab`, `streamlit`, `pandas`

---

## Documentation Coverage (This Reconstruction)

| Document | Status | Purpose |
|----------|--------|---------|
| 00_RECONSTRUCTION_OVERVIEW.md | ✅ | This file |
| 01_COMPLETE_DIRECTORY_STRUCTURE.md | ✅ | Complete file inventory |
| 02_FILE_BY_FILE_DOCUMENTATION.md | 🔄 | In progress |
| 03_TECHNOLOGY_AND_DEPENDENCY_MAP.md | 📋 | Planned |
| 04_SYSTEM_ARCHITECTURE.md | 📋 | Planned |
| 05_BACKEND_RECONSTRUCTION.md | 📋 | Planned |
| 06_FRONTEND_RECONSTRUCTION.md | 📋 | Planned |
| 07_DATABASE_RECONSTRUCTION.md | 📋 | Planned |
| 08_DOCUMENT_INGESTION_RECONSTRUCTION.md | 📋 | Planned |
| 09_RAG_PIPELINE_RECONSTRUCTION.md | 📋 | Planned |
| 10_LLM_AND_PROMPT_ENGINEERING.md | 📋 | Planned |
| 11_AUTHENTICATION_AND_SECURITY.md | 📋 | Planned |
| 12_TESTING_AND_VALIDATION.md | 📋 | Planned |
| 13_DEPLOYMENT_AND_OPERATIONS.md | 📋 | Planned |
| 14_REBUILD_FROM_ZERO.md | 📋 | Planned |
| 15_UNRESOLVED_INFORMATION.md | 📋 | Planned |
| 16_SOURCE_REFERENCE_INDEX.md | 📋 | Planned |

---

*End of Reconstruction Overview*