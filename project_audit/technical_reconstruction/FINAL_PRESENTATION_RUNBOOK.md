# Final Presentation Runbook — Sahabat Data BPS Demak (RAG3321)

**Purpose:** Executable step-by-step runbook for internship presentation and on-site BPS Demak intranet demonstration.

---

## 1. Prerequisites
- Python `3.12` (`py -3.12`, with `requirements.txt` installed)
- Node.js `20+` and `npm`
- For **live RAG Q&A**: Network/VPN access to BPS Demak intranet PostgreSQL (`10.133.21.24:5433`, database `bps_rag3321`) + valid `GEMINI_API_KEY` (recommended) or valid `GROQ_API_KEY` (`llama-3.1-8b-instant`).

## 2. Installation & Build
```bash
# Python dependencies
py -3.12 -m pip install -r requirements.txt

# Frontend build (required if serving SPA from FastAPI on port 8000)
cd frontend
npm ci
npm run build
cd ..
```

## 3. Environment Configuration (`.env`)
Copy `.env.example` to `.env` and configure without committing secrets:
- **Database:** `DB_HOST`, `DB_PORT`, `DB_DATABASE`, `DB_USERNAME`, `DB_PASSWORD`
- **LLM (Recommended for Demo):** `LLM_PROVIDER=gemini`, `GEMINI_API_KEY=<your_key>`, `GEMINI_MODEL=gemini-3.1-flash-lite`
- **Auth (Local Demo):** `APP_ENV=development`, `ENABLE_MOCK_LOGIN=true`, `ADMIN_JWT_SECRET=<random_string>`
- **Auth (Production):** `APP_ENV=production`, `ENABLE_MOCK_LOGIN=false`, strong `ADMIN_JWT_SECRET`

## 4. Startup Commands

### Option A: Unified Production-Style Local Server (Recommended for Demo)
```bash
py -3.12 -m uvicorn chatbot.api:app --host 127.0.0.1 --port 8000
```
- **Public Chatbot:** `http://127.0.0.1:8000/`
- **Admin Command Center:** `http://127.0.0.1:8000/admin/`
- **Swagger API Docs:** `http://127.0.0.1:8000/docs`

### Option B: Dual Dev Servers
- Windows: run `run_dashboard.bat` (FastAPI on `8000` + Vite on `5173`)
- Linux/macOS: `bash run_dashboard.sh`

## 5. Authentication & Demo Flow
1. **Health Verification:** Open `http://127.0.0.1:8000/api/system/health` (`status: "healthy"` when on intranet; `"degraded"` when DB is offline).
2. **Public Chatbot Demo (`/`):**
   - Greeting: *"Halo, siapa kamu dan data apa saja yang tersedia?"* → Fast Conversational Mode.
   - Statistical Query (requires intranet DB + LLM key): *"Berapa jumlah penduduk di Kecamatan Sayung pada tahun 2024?"* → Grounded RAG answer + publication citation & PDF preview link.
   - Follow-up Query: *"Kalau di Kecamatan Demak tahun 2024?"* → Contextual follow-up resolution.
   - Out-of-Scope Abstention: *"Berapa jumlah penduduk Kota Tokyo tahun 2024?"* → Declines without fabricating BPS data.
3. **Admin Portal Demo (`/admin/login`):**
   - In dev mode (`APP_ENV=development`), use mock login or SIPETRA SSO (if on intranet with SIPETRA credentials) to explore **Ingestion Hub**, **Data & Table Explorer**, **Audit & Konsistensi**, **Vector Observability**, and **System Logs**.

## 6. Offline Behavior (Outside BPS Intranet)
- Backend, frontend UI, conversational greetings, admin login, and `/api/system/health` (`status: "degraded"`) all work offline.
- Statistical RAG queries return HTTP `503` (`Layanan basis data statistik sedang tidak tersedia. Silakan coba beberapa saat lagi.`) cleanly without crashing or fabricating numbers.
- Automated proof can be demonstrated via `py -3.12 -m pytest` (183 offline/mocked tests) and `node --test` (13 frontend tests).

## 7. Intranet Validation Commands (Run On-Site Before Live Demo)
```bash
PYTHONPATH=. py -3.12 scratch/verify_db_readonly.py
py -3.12 -m pytest tests/test_postgres_connection.py tests/test_postgres_schema.py tests/test_hybrid_retrieval.py tests/test_chatbot_integration.py -p no:cacheprovider -q
py -3.12 -m pytest tests/benchmarks/test_golden_benchmark.py -p no:cacheprovider -q
```
