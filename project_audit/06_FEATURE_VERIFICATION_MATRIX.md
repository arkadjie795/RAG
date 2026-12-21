# Feature Verification Matrix

| Feature | Source Files | Implementation Evidence | Test Evidence | Status | Limitations |
|---------|--------------|------------------------|---------------|--------|-------------|
| Dual-Portal Web UI | chatbot/api.py, frontend/src/views/ | FastAPI serves Vue 3 SPA at / and /admin/* | Build succeeds, Docker serves both | VERIFIED | Requires Docker or separate dev servers |
| Public Chat (Streaming) | chatbot/api.py, chatbot/bot.py, frontend/src/lib/api.js | SSE endpoint /api/chat/stream yields status,metadata,token,done | 6 streaming tests pass | VERIFIED | Fallback to non-streaming if SSE fails |
| Admin Ingestion Hub | api/routers/ingestion.py, IngestionHubView.vue | 5 pipeline modes, real-time progress polling, stop button | Manual verification | VERIFIED | Single job at a time (global lock) |
| Data Explorer (3 Tabs) | api/routers/data_viewer.py, DataExplorerView.vue | Publications, PDF Tables, BPS API Tables with taxonomy | Manual verification | VERIFIED | Requires VPN for PostgreSQL |
| Proof of Data Drawer | data_viewer.py, ProofOfDataDrawer.vue | Full table detail, NIL/ZERO status, quality warnings | Manual verification | VERIFIED | Quality warning only detects merged columns |
| Cross-Check (API vs PDF) | data_viewer.py, TableCrossCheckModal.vue | Keyword matching, row-by-row comparison | Manual verification | PARTIAL | Heuristic matching may miss tables |
| SIPETRA SSO (OAuth2) | auth.py, api.js | RFC 6749 compliant redirect, token exchange, profile fetch | Manual verification with credentials | VERIFIED | Requires valid SIPETRA client_id/secret |
| Hybrid Retrieval (HNSW+FTS+RRF) | hybrid_search.py, rag_feeder.py | Single SQL with 2 CTEs + RRF fusion (k=60), entity pre-filter | 6 hybrid retriever tests pass | VERIFIED | Falls back to dense-only on error |
| Embedding Cache (PG + Memory) | embedder.py | 2-tier: memory Dict + PG embedding_cache (MD5 key) | 2 thread-safety tests pass, 99% hit rate | VERIFIED | No cache invalidation |
| Statistical Symbol Preservation | table_cleaner.py | StatisticalCell with ValueStatus: NIL, ZERO, NEGLIGIBLE, REVISED, PROVISIONAL | Unit tests in audit plan | VERIFIED | Requires correct PDF extraction |
| Indonesian Number Formatting | json_builder.py, data_viewer.py | Dot thousands, comma decimals (1.234,56), preserves NIL/ZERO | Used in RAG context, UI, CSV | VERIFIED | Consistent across all outputs |
| Batched DB Queries (N+1 Elimination) | rag_feeder.py | _load_table_previews_batch (1 IN query), _resolve_publication_links (max 2 queries) | 4 unit tests pass | VERIFIED | Priority ordering preserved |
| Session Hygiene & Citation Persistence | memory.py, bot.py | Bounded DB load, citations in chat_messages.citations JSONB | 12 session hygiene tests pass | VERIFIED | In-memory cache only |
| Multi-Provider LLM with Fallback | llm_client.py | Gemini (4-model chain) to OpenAI to Groq (7-model) to Ollama to Mock | Cooldown test passes | VERIFIED | Requires API keys for non-mock |
| PDF Extraction Pipeline | pdf_pipeline.py, table_extractor.py, ocr_handler.py | pdfplumber grid + borderless + watermark filter, RapidOCR fallback | Pipeline E2E test passes, 586 PDFs processed | VERIFIED | OCR quality varies |
| BPS Web API Ingestion | bps_api_client.py, bps_table_parser.py | Official webapi.bps.go.id client, static/dynamic tables, taxonomy | 5 modes, 270 static + 226 dynamic tables | VERIFIED | Requires BPS API key, rate-limited |
| Docker Deployment | Dockerfile, docker-compose.yml, deploy.sh | Multi-stage: Node 20 + Python 3.11-slim, torch CPU, HF cache volume | docker compose up succeeds | VERIFIED | Torch CPU saves ~2.3GB |
| Vector Index Management | postgres_store.py, ensure_vector_indexes.py | HNSW + GIN index creation idempotent, script returns exit code | Script test passes | VERIFIED | Must run after schema changes |
| Legacy Streamlit GUI | app.py | Standalone Streamlit with BPS branding, chat, filters | Manual verification | DEPRECATED | Superseded by Vue 3 frontend |
