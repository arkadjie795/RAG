# Chat Latency Optimization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `/api/chat/stream` feel responsive and reduce end-to-end reply time by measuring stage latency, removing N+1 DB work in RAG feeding, tuning/ensuring vector indexes, and emitting early SSE status events.

**Architecture:** Keep the existing SSE flow (`chatbot/api.py` -> `BPSChatbot.stream_ask()` -> `RAGFeeder.feed_context()` -> `HybridRetriever.search()` + LLM stream). Add `time.perf_counter()` instrumentation around each stage, batch publication-link and table-preview lookups into fixed SQL queries on one connection, make `hnsw.ef_search` configurable and add an idempotent `vector_chunks` index-ensure path, then emit an early `status` SSE event before retrieval so the UI stops looking frozen.

**Tech Stack:** Python 3.10+ / FastAPI / httpx / psycopg2 / pgvector (HNSW + tsvector) / loguru / Vue 3 (Vite) / existing `unittest` + `pytest` test suite.

**Spec:** User request (2026-12-15): "sekali chat bisa sampai 13 detik balesnya. itu yang bikin lama apa? pencarian datanya atau apa? kalau di bikin indexing gimana?" Scope this plan to latency only (not UI restyle).

## Global Constraints

- Do not break the existing chat API contract: `POST /api/chat` and `POST /api/chat/stream` keep current fields; only additive SSE event/metadata fields allowed.
- Keep DB backend fallback behavior (`pgsql` hybrid path vs local vector store fallback) intact.
- Use existing DB helpers (`config.database.get_db_connection` / `get_db_cursor`) and loguru logger; no new dependencies.
- PostgreSQL is the production store (`settings.DB_CONNECTION` pgsql, pgvector). Any index DDL must be idempotent (`IF NOT EXISTS`) and safe to run more than once.
- Do not hardcode secrets; keep using `config.settings` / `chatbot.config.bot_config`.
- Frontend must remain compatible with current `token`/`metadata`/`done` SSE events and the existing non-streaming POST fallback.

## File Structure

- Modify: `chatbot/rag_feeder.py` — owns retrieval enrichment; add per-stage timing, batch link lookup, batch table-preview lookup, and a single-connection context builder.
- Modify: `chatbot/bot.py` — owns stream orchestration; emit early `status` SSE event and include timing fields in metadata/done payloads.
- Modify: `modules/retrieval/hybrid_search.py` — owns pgvector+FTS SQL; make `ef_search`/candidate limits configurable (no behavior change at default).
- Modify: `modules/storage/postgres_store.py` — owns vector chunk storage; add `ensure_vector_search_indexes()` for HNSW/GIN indexes (idempotent).
- Modify: `frontend/src/lib/api.js` — owns SSE parsing; forward additive `status` events.
- Modify: `frontend/src/views/public/PublicChatView.vue` — owns chat loading text; show status text from SSE instead of a fixed string.
- Create: `tests/test_chat_latency.py` — unit tests for timing/batching/status behavior (no live DB/LLM required; mock DB + embedder).
- Create: `scripts/ensure_vector_indexes.py` — manual/idempotent index ensure script for operators (runs `ensure_vector_search_indexes()`).

## Review Focus

- First token is still delayed until retrieval completes: verify an early `status` SSE event is emitted before `feed_context()` returns and the UI renders it.
- Batching changes accidentally change which link/table is selected (wrong `link_publikasi` or wrong table preview): pin selection by `publication_id`/`title` and by `table_id` candidate order with tests.
- HNSW/GIN index creation locks production or fails on missing `pgvector`/column: DDL must be idempotent and the script must report/exit non-zero on error; do not auto-run on import.
- Hybrid search tuning regresses relevance (too-small `ef_search`/limits): defaults must keep current behavior (`ef_search=300`, limit 50) unless explicitly configured.
- SSE parsing breaks on unknown/additive events: frontend must ignore unknown event types and keep existing token/metadata/done handling.

---

### Task 1: Instrument retrieval stages (prove where 13s goes)

**Files:**
- Modify: `chatbot/rag_feeder.py`
- Test: `tests/test_chat_latency.py`

**Interfaces:**
- Consumes: `HybridRetriever.search()` result shape (`chunk_id`, `score`, `representasi_teks`, `metadata`).
- Produces: `RAGFeeder.feed_context(... ) -> Dict[str, Any]` keeps `context_text/chunks/citations/total_retrieved` and adds additive `timings: Dict[str, float]` (milliseconds) with keys at least `search_ms`, `enrich_ms`, `total_ms`.

- [ ] **Step 1: Write the failing test**

```python
def test_feed_context_returns_timings_and_counts(monkeypatch):
    feeder = make_feeder_with_fake_search([fake_table_result(), fake_text_result()])
    out = feeder.feed_context("berapa penduduk demak 2024", tahun="2024")
    assert out["total_retrieved"] == 2
    assert set(["search_ms", "enrich_ms", "total_ms"]).issubset(out["timings"].keys())
    assert all(v >= 0 for v in out["timings"].values())
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_chat_latency.py::test_feed_context_returns_timings_and_counts -v`
Expected: FAIL with `KeyError: 'timings'` (field not returned yet).

- [ ] **Step 3: Implement timing in `chatbot/rag_feeder.py`**

Add `import time` and wrap search + enrichment with `time.perf_counter()`; log a single info line `[RAGFeeder] timings total=...ms search=...ms enrich=...ms chunks=...`; return `timings` in the result dict.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_chat_latency.py::test_feed_context_returns_timings_and_counts -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add tests/test_chat_latency.py chatbot/rag_feeder.py
git commit -m "perf(chatbot): instrument RAG feeder stage timings"
```

### Task 2: Batch publication-link lookup (remove per-title N+1)

**Files:**
- Modify: `chatbot/rag_feeder.py`
- Test: `tests/test_chat_latency.py`

**Interfaces:**
- Produces: `RAGFeeder._resolve_publication_links(doc_ids: set[str], doc_titles: set[str]) -> Dict[str, str]` returning a map keyed by `publication_id` AND by exact `title` for matches; uses at most 2 SQL statements total (one `IN` by id, one `IN` by title) on one connection.

- [ ] **Step 1: Write the failing test**

```python
def test_resolve_publication_links_batches_queries(monkeypatch):
    feeder = make_feeder_with_fake_search([])
    calls, fake_conn = make_fake_db(rows_by_sql=[[("id1","https://a")],[("Judul B","https://b")]])
    monkeypatch.setattr("chatbot.rag_feeder.get_db_connection", lambda: fake_conn)
    links = feeder._resolve_publication_links({"id1"}, {"Judul B"})
    assert links["id1"] == "https://a" and links["Judul B"] == "https://b"
    assert len(calls) == 2  # one IN-by-id, one IN-by-title (no per-title loop)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_chat_latency.py::test_resolve_publication_links_batches_queries -v`
Expected: FAIL because `_resolve_publication_links` does not exist / call count > 2.

- [ ] **Step 3: Implement `_resolve_publication_links` and wire it into `feed_context`**

Extract link resolution into `_resolve_publication_links`; build `id IN %s` and `title IN %s` (pass tuples), one cursor/connection; keep the existing “prefer id, then title” selection when building citations.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_chat_latency.py::test_resolve_publication_links_batches_queries -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add tests/test_chat_latency.py chatbot/rag_feeder.py
git commit -m "perf(chatbot): batch publication link lookup"
```

### Task 3: Batch table-preview lookup (remove per-chunk connection/query loop)

**Files:**
- Modify: `chatbot/rag_feeder.py`
- Test: `tests/test_chat_latency.py`

**Interfaces:**
- Produces: `RAGFeeder._load_table_previews_batch(items: list[dict], max_rows: int) -> Dict[str, dict]` keyed by the original candidate key; issues a single `WHERE table_id = ANY(%s)` (or one `IN` query) per batch on one connection; preserves candidate priority order (first candidate that exists wins).
- Consumes: each item has `key` (the chunk/table id used for lookup) and `candidates: list[str]` (same candidate list currently built inside `_load_granular_table_preview`).

- [ ] **Step 1: Write the failing test**

```python
def test_load_table_previews_batch_single_query(monkeypatch):
    feeder = make_feeder_with_fake_search([])
    # db returns only the 2nd candidate -> it must win for that item
    calls, fake_conn = make_fake_db(rows_by_sql=[[("doc_table_2", ["col"], [{"col":1}], "N/A","BPS","T")]])
    monkeypatch.setattr("chatbot.rag_feeder.get_db_connection", lambda: fake_conn)
    out = feeder._load_table_previews_batch([{"key":"k1","candidates":["doc_table_1","doc_table_2"]}], max_rows=35)
    assert out["k1"]["table_title"] == "T"
    assert len(calls) == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_chat_latency.py::test_load_table_previews_batch_single_query -v`
Expected: FAIL because `_load_table_previews_batch` does not exist / call count != 1.

- [ ] **Step 3: Implement batch preview + wire into `feed_context`**

Collect table chunks needing preview, compute candidate ids with the existing regex logic, fetch all matching rows in one query, pick first-existing candidate per item (preserve priority), format via the existing markdown formatting logic (extract a small helper to avoid duplication). Fall back to disk read only for the (rare) path-less case; do not open a DB connection per chunk.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_chat_latency.py::test_load_table_previews_batch_single_query -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add tests/test_chat_latency.py chatbot/rag_feeder.py
git commit -m "perf(chatbot): batch table preview lookup"
```

### Task 4: Make hybrid search tunable and keep defaults safe

**Files:**
- Modify: `modules/retrieval/hybrid_search.py`
- Modify: `chatbot/config.py`
- Test: `tests/test_chat_latency.py`

**Interfaces:**
- Produces: `HybridRetriever.__init__(..., ef_search: int = 300, candidate_limit: int = 50)` and `search(...)` uses `self.ef_search`/`self.candidate_limit` (defaults preserve current behavior).
- Produces: `ChatbotConfig` gains `HYBRID_EF_SEARCH: int = 300` and `HYBRID_CANDIDATE_LIMIT: int = 50` (env-overridable via existing pydantic-settings).

- [ ] **Step 1: Write the failing test**

```python
def test_hybrid_retriever_uses_configured_ef_search(monkeypatch):
    calls = {}
    class FakeCursor:
        def execute(self, sql, params=None):
            calls.setdefault("sql", []).append(sql)
        def fetchall(self): return []
    # ... wire fake connection/embedder ...
    r = HybridRetriever(embedder=fake_embedder, ef_search=80, candidate_limit=20)
    r.search("jumlah penduduk", top_k=5)
    assert any("SET LOCAL hnsw.ef_search = 80" in s for s in calls["sql"])
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_chat_latency.py::test_hybrid_retriever_uses_configured_ef_search -v`
Expected: FAIL (constructor does not accept `ef_search` / value stays 300).

- [ ] **Step 3: Implement config knobs**

Add fields to `ChatbotConfig`; thread them through `HybridRetriever.__init__` and into the SQL (`LIMIT {self.candidate_limit}` in both CTEs) and `SET LOCAL hnsw.ef_search = {int(self.ef_search)}`; validate/coerce to int to avoid SQL injection.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_chat_latency.py::test_hybrid_retriever_uses_configured_ef_search -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add tests/test_chat_latency.py chatbot/config.py modules/retrieval/hybrid_search.py
git commit -m "perf(retrieval): make hybrid ef_search and candidate limit configurable"
```

### Task 5: Ensure vector search indexes (HNSW + GIN) idempotently

**Files:**
- Modify: `modules/storage/postgres_store.py`
- Create: `scripts/ensure_vector_indexes.py`
- Test: `tests/test_chat_latency.py`

**Interfaces:**
- Produces: `PostgresVectorStore.ensure_vector_search_indexes() -> list[str]` that executes idempotent DDL (only if columns exist): `CREATE INDEX IF NOT EXISTS idx_vector_chunks_embedding_hnsw ON vector_chunks USING hnsw (embedding vector_cosine_ops)` and `CREATE INDEX IF NOT EXISTS idx_vector_chunks_tsv_gin ON vector_chunks USING gin (tsv)`; returns the statements executed. No call from import/startup.

- [ ] **Step 1: Write the failing test**

```python
def test_ensure_vector_search_indexes_emits_hnsw_and_gin(monkeypatch):
    store = PostgresVectorStore.__new__(PostgresVectorStore)
    executed, fake_conn = make_fake_db_for_ddl(cols={"embedding","tsv"})
    monkeypatch.setattr("modules.storage.postgres_store.get_db_connection", lambda: fake_conn)
    stmts = store.ensure_vector_search_indexes()
    joined = "\n".join(s.lower() for s in stmts)
    assert "using hnsw" in joined and "using gin" in joined
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_chat_latency.py::test_ensure_vector_search_indexes_emits_hnsw_and_gin -v`
Expected: FAIL because method does not exist.

- [ ] **Step 3: Implement index ensure + script**

Add `ensure_vector_search_indexes()` (check `information_schema.columns` like `ensure_taxonomy_schema` does; guard each DDL; commit). Create `scripts/ensure_vector_indexes.py` that instantiates `PostgresVectorStore()`, calls the method, prints statements, exits 1 on exception.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_chat_latency.py::test_ensure_vector_search_indexes_emits_hnsw_and_gin -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add tests/test_chat_latency.py modules/storage/postgres_store.py scripts/ensure_vector_indexes.py
git commit -m "perf(db): add idempotent HNSW/GIN index ensure for vector_chunks"
```

### Task 6: Emit early SSE status + surface it in the UI

**Files:**
- Modify: `chatbot/bot.py`
- Modify: `frontend/src/lib/api.js`
- Modify: `frontend/src/views/public/PublicChatView.vue`
- Test: `tests/test_chat_latency.py`

**Interfaces:**
- Produces: `BPSChatbot.stream_ask()` yields `{"type":"status","message":"Mencari data statistik..."}` before calling `feed_context()` (data mode), and includes additive `timings` in the `metadata` event when available.
- Produces: `streamPublicChatMessage(payload, onChunk, onMetadata, onStatus)` forwards `type=="status"`; existing 3-arg callers remain valid.
- Produces: loading indicator text binds to reactive `loadingStatus` (default current copy) updated by `onStatus`.

- [ ] **Step 1: Write the failing test**

```python
def test_stream_ask_emits_status_before_retrieval(monkeypatch):
    events = []
    bot = make_bot_with_slow_feed(events)  # feed records when called
    gen = bot.stream_ask("berapa penduduk demak 2024", session_id="s1")
    first = next(gen)
    assert first["type"] == "status"
    assert "feed_called" in events and events.index("status_yielded") < events.index("feed_called")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_chat_latency.py::test_stream_ask_emits_status_before_retrieval -v`
Expected: FAIL (first event is `metadata`, no `status`).

- [ ] **Step 3: Implement status event + UI wiring**

In `bot.py` yield a status event before `feed_context()` and add `timings` to metadata; in `api.js` accept optional 4th arg `onStatus` and forward `parsed.type === 'status'`; in `PublicChatView.vue` add `loadingStatus` ref, pass handler, render `{{ loadingStatus }}`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_chat_latency.py::test_stream_ask_emits_status_before_retrieval -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add tests/test_chat_latency.py chatbot/bot.py frontend/src/lib/api.js frontend/src/views/public/PublicChatView.vue
git commit -m "perf(chat): emit early retrieval status over SSE"
```

### Task 7: Verification (no live-DB dependency)

**Files:**
- Modify: none (verification only)

- [ ] **Step 1: Run the new latency unit tests**

Run: `pytest tests/test_chat_latency.py -v`
Expected: PASS (all tests).

- [ ] **Step 2: Run existing chatbot/router tests for regression**

Run: `pytest tests/test_chatbot_integration.py tests/test_backend_api_routers.py -v`
Expected: PASS, or pre-existing failures documented with evidence.

- [ ] **Step 3: Frontend build sanity**

Run: `npm run build` (in `frontend/`)
Expected: build succeeds.

- [ ] **Step 4: Manual smoke (when DB+LLM available)**

Run: start backend, ask one question, confirm UI shows status immediately and backend logs `[RAGFeeder] timings ...` plus `[HybridRetriever]` line; record numbers in commit/PR note.
Expected: status visible <1s after send; timings identify dominant stage.

- [ ] **Step 5: Commit (only if fixes were needed)**

```bash
git add -A
git commit -m "test: verify chat latency optimization"
```

## Notes / Measurement

- The 13s number is end-to-end perception. Instrumentation (Task 1) is the source of truth: if `search_ms` dominates, tune `HYBRID_EF_SEARCH` (e.g. 80) and confirm indexes exist (Task 5); if LLM TTFT dominates, the win is perceived-latency (Task 6) + model choice, not DB indexing.
- Index creation on a large `vector_chunks` table can take minutes and lock writes depending on Postgres version/options; run `scripts/ensure_vector_indexes.py` in a maintenance window and capture its output.
- Do NOT run `ensure_vector_search_indexes()` at app import/startup.
