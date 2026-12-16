"""Latency instrumentation tests for the chat RAG path.

These tests are DB-free and LLM-free: retrieval and embedding are replaced
with in-memory fakes so `RAGFeeder.feed_context()` can run offline.
"""
import json
import re
import sys
import threading
import types

import pytest
from fastapi.testclient import TestClient
from loguru import logger

from chatbot.api import app
from chatbot.bot import BPSChatbot
from chatbot.config import ChatbotConfig, bot_config
from chatbot.llm_client import LLMClient
from chatbot.memory import ChatSession
from chatbot.rag_feeder import RAGFeeder
from modules.retrieval.hybrid_search import HybridRetriever
from modules.storage.postgres_store import PostgresVectorStore
from modules.vectorization.embedder import VectorEmbedder


class FakeHybridRetriever:
    """Stand-in for HybridRetriever that returns canned search results."""

    def __init__(self, results):
        self.results = results
        self.calls = []

    def search(self, **kwargs):
        self.calls.append(kwargs)
        return list(self.results)


class DummyEmbedder:
    """Embedder that never loads a model."""

    def __init__(self):
        self.calls = []

    def generate_embeddings(self, texts):
        self.calls.append(list(texts))
        return [[0.0, 0.0, 0.0, 0.0] for _ in texts]

    def _init_model(self):
        return None


class DummyVectorStore:
    """Local vector-store stand-in (unused when a hybrid retriever is set)."""

    def __init__(self):
        self.calls = []

    def search_with_prefilter(self, **kwargs):
        self.calls.append(kwargs)
        return []


class FakeDBCursor:
    """Minimal cursor: records statements, serves queued rows.

    `rows` is a single result set shared by every statement. Pass `batches`
    instead to serve one result set per `execute()` call (needed when code
    runs several statements on one cursor); once the batches run out further
    statements see an empty result set.
    """

    def __init__(self, rows=None, batches=None):
        self.rows = list(rows or [])
        self._batches = list(batches or [])
        self._batched = batches is not None
        self.executed = []

    def execute(self, sql, params=None):
        self.executed.append((sql, params))
        if self._batched:
            self.rows = list(self._batches.pop(0)) if self._batches else []

    def fetchone(self):
        return self.rows.pop(0) if self.rows else None

    def fetchall(self):
        rows, self.rows = self.rows, []
        return rows

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def make_fake_db(rows=None, batches=None):
    """Return a drop-in replacement for config.database.get_db_cursor.

    The returned callable exposes `.cursor` so tests can inspect executed SQL.
    """
    cursor = FakeDBCursor(rows, batches=batches)

    def _get_db_cursor(*args, **kwargs):
        return cursor

    _get_db_cursor.cursor = cursor
    return _get_db_cursor


class FakeDBConnection:
    """Minimal psycopg2-style connection: context manager + fake cursor."""

    def __init__(self, rows=None, batches=None):
        self.cursor_obj = FakeDBCursor(rows, batches=batches)
        self.commit_calls = 0

    def cursor(self):
        return self.cursor_obj

    def commit(self):
        self.commit_calls += 1

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def make_fake_connection(rows=None, batches=None):
    """Return a drop-in replacement for hybrid_search.get_db_connection.

    The returned callable exposes `.conn` so tests can inspect executed SQL.
    """
    conn = FakeDBConnection(rows, batches=batches)

    def _get_db_connection(*args, **kwargs):
        return conn

    _get_db_connection.conn = conn
    return _get_db_connection


def executed_sql(fake_connection):
    return [sql for sql, _ in fake_connection.conn.cursor_obj.executed]


def fake_table_result(**overrides):
    """Hybrid-search result shaped like a granular statistical table chunk."""
    metadata = {
        "dokumen_id": "pub_001",
        "dokumen_sumber": "Kabupaten Demak Dalam Angka 2024",
        "tahun": "2024",
        "halaman": "120",
        "daerah": "Kabupaten Demak",
        "kategori": "Penduduk",
        "tipe_konten": "tabel",
        "judul_tabel": "Jumlah Penduduk menurut Kecamatan",
        "tabel_id": "tabel_1",
        "file_json_tabel": None,
    }
    metadata.update(overrides.pop("metadata", {}))
    result = {
        "chunk_id": "chunk_tabel_1",
        "score": 0.02,
        "representasi_teks": "Jumlah penduduk Demak 2024: 1.200.000 jiwa",
        "metadata": metadata,
    }
    result.update(overrides)
    return result


def fake_text_result(**overrides):
    """Hybrid-search result shaped like a narrative text chunk."""
    metadata = {
        "dokumen_id": "pub_002",
        "dokumen_sumber": "Statistik Daerah Kabupaten Demak 2024",
        "tahun": "2024",
        "halaman": "15",
        "daerah": "Kabupaten Demak",
        "kategori": "Penduduk",
        "tipe_konten": "teks",
        "judul_tabel": "",
        "file_json_tabel": None,
    }
    metadata.update(overrides.pop("metadata", {}))
    result = {
        "chunk_id": "chunk_teks_1",
        "score": 0.015,
        "representasi_teks": "Penduduk Kabupaten Demak pada 2024 tercatat 1.200.000 jiwa.",
        "metadata": metadata,
    }
    result.update(overrides)
    return result


def make_feeder_with_fake_search(results):
    """Build a RAGFeeder whose retrieval is served from memory."""
    feeder = RAGFeeder(embedder=DummyEmbedder(), vector_store=DummyVectorStore())
    feeder.hybrid_retriever = FakeHybridRetriever(results)
    return feeder


@pytest.fixture
def fake_db(monkeypatch):
    """Route every rag_feeder DB cursor through an in-memory fake."""
    fake_cursor_factory = make_fake_db()
    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", fake_cursor_factory)
    return fake_cursor_factory


def test_feed_context_returns_timings_and_counts(fake_db):
    feeder = make_feeder_with_fake_search([fake_table_result(), fake_text_result()])
    out = feeder.feed_context("berapa penduduk demak 2024", tahun="2024")

    assert out["total_retrieved"] == 2
    assert set(["search_ms", "enrich_ms", "total_ms"]).issubset(out["timings"].keys())
    assert all(v >= 0 for v in out["timings"].values())


def test_feed_context_keeps_existing_contract_fields(fake_db):
    feeder = make_feeder_with_fake_search([fake_table_result(), fake_text_result()])
    out = feeder.feed_context("berapa penduduk demak 2024", tahun="2024")

    assert set(out.keys()) == {
        "context_text",
        "chunks",
        "citations",
        "total_retrieved",
        "timings",
    }
    assert isinstance(out["context_text"], str)
    assert [c["chunk_id"] for c in out["chunks"]] == ["chunk_tabel_1", "chunk_teks_1"]
    assert len(out["citations"]) == 2
    # Total must be at least the sum of the measured stages.
    assert out["timings"]["total_ms"] >= out["timings"]["search_ms"]
    assert out["timings"]["total_ms"] >= out["timings"]["enrich_ms"]


def test_feed_context_logs_single_timings_line(fake_db):
    feeder = make_feeder_with_fake_search([fake_table_result(), fake_text_result()])

    messages = []
    handler_id = logger.add(lambda message: messages.append(message.record["message"]), level="INFO")
    try:
        feeder.feed_context("berapa penduduk demak 2024", tahun="2024")
    finally:
        logger.remove(handler_id)

    timings_lines = [m for m in messages if m.startswith("[RAGFeeder] timings")]
    # Exactly one info-level line per feed_context call.
    assert messages == timings_lines
    assert len(timings_lines) == 1
    assert re.fullmatch(
        r"\[RAGFeeder\] timings total=[0-9.]+ms search=[0-9.]+ms enrich=[0-9.]+ms chunks=2",
        timings_lines[0],
    )


def test_resolve_publication_links_batches_queries(monkeypatch):
    feeder = make_feeder_with_fake_search([])
    fake_db = make_fake_db(batches=[
        [("pub_001", "https://a")],
        [("Kabupaten Demak Dalam Angka 2024", "https://b")],
    ])
    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", fake_db)

    links = feeder._resolve_publication_links({"pub_001"}, {"Kabupaten Demak Dalam Angka 2024"})

    assert links["pub_001"] == "https://a"
    assert links["Kabupaten Demak Dalam Angka 2024"] == "https://b"
    executed = fake_db.cursor.executed
    # Exactly one IN-by-id statement and one IN-by-title statement: no per-title loop.
    assert len(executed) == 2
    assert "publication_id IN" in executed[0][0]
    assert "title IN" in executed[1][0]
    assert tuple(executed[0][1]) == ("pub_001",)
    assert tuple(executed[1][1]) == ("Kabupaten Demak Dalam Angka 2024",)


def test_resolve_publication_links_skips_unneeded_queries(monkeypatch):
    feeder = make_feeder_with_fake_search([])

    ids_only = make_fake_db(batches=[[("pub_001", "https://a")]])
    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", ids_only)
    assert feeder._resolve_publication_links({"pub_001"}, set()) == {"pub_001": "https://a"}
    assert len(ids_only.cursor.executed) == 1

    titles_only = make_fake_db(batches=[[("Judul B", "https://b")]])
    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", titles_only)
    assert feeder._resolve_publication_links(set(), {"Judul B"}) == {"Judul B": "https://b"}
    assert len(titles_only.cursor.executed) == 1

    empty = make_fake_db()
    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", empty)
    assert feeder._resolve_publication_links(set(), set()) == {}
    assert empty.cursor.executed == []


def test_load_table_previews_batch_single_query(monkeypatch):
    feeder = make_feeder_with_fake_search([])
    # The DB only knows the 2nd candidate, so it must win for that item.
    fake_db = make_fake_db(batches=[
        [("doc_table_2", ["col"], [{"col": 1}], "N/A", "BPS", "T")],
    ])
    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", fake_db)

    out = feeder._load_table_previews_batch(
        [{"key": "k1", "candidates": ["doc_table_1", "doc_table_2"]}],
        max_rows=35,
    )

    assert out["k1"]["table_title"] == "T"
    calls = fake_db.cursor.executed
    # One SQL statement for the whole batch, not one per candidate.
    assert len(calls) == 1
    sql, params = calls[0]
    assert "FROM statistical_tables" in sql
    assert "table_id IN" in sql
    assert tuple(params) == ("doc_table_1", "doc_table_2")


def test_load_table_previews_batch_keeps_candidate_priority(monkeypatch):
    feeder = make_feeder_with_fake_search([])
    # Rows arrive out of candidate order on purpose: priority must come from the
    # item's candidate list, not from the DB row order.
    fake_db = make_fake_db(batches=[[
        ("doc_table_2", ["col"], [{"col": 2}], None, None, "Second"),
        ("doc_table_1", ["col"], [{"col": 1}], None, None, "First"),
        ("doc_table_3", ["col"], [{"col": 3}], None, None, "Third"),
    ]])
    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", fake_db)

    out = feeder._load_table_previews_batch([
        {"key": "k1", "candidates": ["doc_table_1", "doc_table_2"]},
        {"key": "k2", "candidates": ["doc_missing", "doc_table_3"]},
    ], max_rows=35)

    # k1's first candidate exists and wins; k2's first is absent so the next wins.
    assert out["k1"]["table_title"] == "First"
    assert out["k2"]["table_title"] == "Third"
    executed = fake_db.cursor.executed
    assert len(executed) == 1
    assert tuple(executed[0][1]) == (
        "doc_table_1",
        "doc_table_2",
        "doc_missing",
        "doc_table_3",
    )


def test_load_table_previews_batch_db_error_returns_empty(monkeypatch):
    feeder = make_feeder_with_fake_search([])

    def _boom(*args, **kwargs):
        raise RuntimeError("db down")

    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", _boom)

    messages = []
    handler_id = logger.add(lambda message: messages.append(message.record["message"]), level="WARNING")
    try:
        out = feeder._load_table_previews_batch(
            [{"key": "k1", "candidates": ["doc_table_1"]}], max_rows=35
        )
    finally:
        logger.remove(handler_id)

    assert out == {}
    assert any(
        m.startswith("[RAGFeeder] PostgreSQL table batch lookup error:") for m in messages
    )


def test_feed_context_falls_back_to_representasi_teks_when_table_batch_fails(monkeypatch):
    feeder = make_feeder_with_fake_search([fake_table_result()])

    def _boom(*args, **kwargs):
        raise RuntimeError("db down")

    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", _boom)

    messages = []
    handler_id = logger.add(lambda message: messages.append(message.record["message"]), level="WARNING")
    try:
        out = feeder.feed_context("berapa penduduk demak 2024", tahun="2024")
    finally:
        logger.remove(handler_id)

    # A failing preview lookup must not fail the chat: the chunk survives with
    # its representasi_teks as the full content.
    assert out["total_retrieved"] == 1
    assert out["chunks"][0]["konten_lengkap"] == out["chunks"][0]["representasi_teks"]
    assert any(
        m.startswith("[RAGFeeder] PostgreSQL table batch lookup error:") for m in messages
    )


def test_feed_context_disk_table_json_skips_batch_db_lookup(monkeypatch, tmp_path):
    table_json = tmp_path / "table_1.json"
    table_json.write_text(
        json.dumps({
            "kolom": ["kecamatan", "jumlah"],
            "records": [{"kecamatan": "Demak", "jumlah": 1200000}],
            "satuan": "jiwa",
            "sumber": "BPS Kabupaten Demak",
            "table_title": "Jumlah Penduduk",
        }),
        encoding="utf-8",
    )

    feeder = make_feeder_with_fake_search([
        fake_table_result(metadata={"file_json_tabel": str(table_json)})
    ])
    fake_db = make_fake_db()
    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", fake_db)

    out = feeder.feed_context("berapa penduduk demak 2024", tahun="2024")

    preview_statements = [
        sql for sql, _ in fake_db.cursor.executed if "statistical_tables" in sql
    ]
    assert preview_statements == []
    assert "| kecamatan | jumlah |" in out["chunks"][0]["konten_lengkap"]


def test_load_granular_table_preview_delegates_to_batch(monkeypatch):
    feeder = make_feeder_with_fake_search([])
    fake_db = make_fake_db(batches=[[
        ("pub_001_tabel_1", ["kecamatan"], [{"kecamatan": "Demak"}], "jiwa", "BPS", "T"),
    ]])
    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", fake_db)

    preview = feeder._load_granular_table_preview(
        json_path_str=None, doc_id="pub_001", table_id="tabel_1", max_rows=35
    )

    assert preview is not None
    assert "| kecamatan |" in preview
    assert "Satuan: jiwa" in preview
    assert len(fake_db.cursor.executed) == 1


def test_feed_context_citation_prefers_id_link_then_title_fallback(monkeypatch):
    feeder = make_feeder_with_fake_search([fake_table_result(), fake_text_result()])
    fake_db = make_fake_db(batches=[
        [("pub_001", "https://id-a")],
        [
            ("Kabupaten Demak Dalam Angka 2024", "https://title-a"),
            ("Statistik Daerah Kabupaten Demak 2024", "https://title-b"),
        ],
        # Batched table-preview lookup for the table chunk (no rows found).
        [],
    ])
    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", fake_db)

    out = feeder.feed_context("berapa penduduk demak 2024", tahun="2024")

    # First citation matched by id (id beats the same title), second only by title.
    assert [c["link_publikasi"] for c in out["citations"]] == ["https://id-a", "https://title-b"]
    # Count by SQL text, not by statement position: preview batching changed
    # how many statements follow the two publication lookups.
    publication_statements = [
        sql for sql, _ in fake_db.cursor.executed if "FROM publications" in sql
    ]
    assert len(publication_statements) == 2
    preview_statements = [
        sql for sql, _ in fake_db.cursor.executed if "statistical_tables" in sql
    ]
    assert len(preview_statements) == 1


def test_hybrid_retriever_uses_configured_ef_search_and_limits(monkeypatch):
    fake_db = make_fake_connection()
    monkeypatch.setattr(
        "modules.retrieval.hybrid_search.get_db_connection", fake_db
    )

    retriever = HybridRetriever(embedder=DummyEmbedder(), ef_search=80, candidate_limit=20)
    results = retriever.search("jumlah penduduk demak 2024", top_k=5)

    assert results == []
    statements = executed_sql(fake_db)
    # SET LOCAL stays in the same cursor/transaction as the hybrid query.
    assert statements[0] == "SET LOCAL hnsw.ef_search = 80;"
    hybrid_sql = statements[1]
    # Both CTEs (dense + lexical) use the configured candidate limit.
    assert hybrid_sql.count("LIMIT 20") == 2
    assert "LIMIT 50" not in hybrid_sql
    # Final top_k limit is still parameterized.
    assert "LIMIT %s" in hybrid_sql


def test_hybrid_retriever_defaults_preserve_current_behavior(monkeypatch):
    # Declared defaults must stay at today's tuned values.
    assert ChatbotConfig.model_fields["HYBRID_EF_SEARCH"].default == 300
    assert ChatbotConfig.model_fields["HYBRID_CANDIDATE_LIMIT"].default == 50

    # Pin the runtime config too so a local .env override cannot skew the test.
    monkeypatch.setattr(bot_config, "HYBRID_EF_SEARCH", 300, raising=False)
    monkeypatch.setattr(bot_config, "HYBRID_CANDIDATE_LIMIT", 50, raising=False)

    fake_db = make_fake_connection()
    monkeypatch.setattr(
        "modules.retrieval.hybrid_search.get_db_connection", fake_db
    )

    retriever = HybridRetriever(embedder=DummyEmbedder())
    assert (retriever.ef_search, retriever.candidate_limit) == (300, 50)

    retriever.search("jumlah penduduk demak 2024", top_k=5)

    statements = executed_sql(fake_db)
    assert statements[0] == "SET LOCAL hnsw.ef_search = 300;"
    assert statements[1].count("LIMIT 50") == 2


def test_hybrid_retriever_floors_out_of_range_values(monkeypatch):
    fake_db = make_fake_connection()
    monkeypatch.setattr(
        "modules.retrieval.hybrid_search.get_db_connection", fake_db
    )

    retriever = HybridRetriever(embedder=DummyEmbedder(), ef_search=0, candidate_limit=-5)
    assert retriever.ef_search == 1
    assert retriever.candidate_limit == 1

    retriever.search("jumlah penduduk demak 2024", top_k=5)

    statements = executed_sql(fake_db)
    # Never emit invalid SQL such as ef_search = 0 or LIMIT 0 / LIMIT -5.
    assert statements[0] == "SET LOCAL hnsw.ef_search = 1;"
    assert statements[1].count("LIMIT 1") == 2
    assert "LIMIT 0" not in statements[1]
    assert "LIMIT -5" not in statements[1]


def test_ensure_vector_search_indexes_emits_hnsw_and_gin(monkeypatch):
    store = PostgresVectorStore.__new__(PostgresVectorStore)
    fake_db = make_fake_connection(batches=[[("embedding",), ("tsv",)]])
    monkeypatch.setattr("modules.storage.postgres_store.get_db_connection", fake_db)

    stmts = store.ensure_vector_search_indexes()

    assert len(stmts) == 2
    joined = "\n".join(s.lower() for s in stmts)
    assert "create index if not exists idx_vector_chunks_embedding_hnsw" in joined
    assert "using hnsw (embedding vector_cosine_ops)" in joined
    assert "create index if not exists idx_vector_chunks_tsv_gin" in joined
    assert "using gin (tsv)" in joined
    assert fake_db.conn.commit_calls == 1
    assert executed_sql(fake_db)[1:] == stmts


def test_ensure_vector_search_indexes_skips_missing_columns(monkeypatch):
    store = PostgresVectorStore.__new__(PostgresVectorStore)

    only_embedding = make_fake_connection(batches=[[("embedding",)]])
    monkeypatch.setattr("modules.storage.postgres_store.get_db_connection", only_embedding)
    stmts = store.ensure_vector_search_indexes()
    assert len(stmts) == 1
    assert "using hnsw" in stmts[0].lower()
    assert only_embedding.conn.commit_calls == 1

    no_cols = make_fake_connection(batches=[[]])
    monkeypatch.setattr("modules.storage.postgres_store.get_db_connection", no_cols)
    assert store.ensure_vector_search_indexes() == []
    assert no_cols.conn.commit_calls == 0


def test_ensure_vector_indexes_script_main_handles_success_and_error(monkeypatch, capsys):
    def _fail_on_import(*args, **kwargs):
        raise AssertionError("get_db_connection must not run on module import")

    monkeypatch.setattr("modules.storage.postgres_store.get_db_connection", _fail_on_import)
    import scripts.ensure_vector_indexes as script_mod

    fake_db = make_fake_connection(batches=[[("embedding",), ("tsv",)]])
    monkeypatch.setattr("modules.storage.postgres_store.get_db_connection", fake_db)
    assert script_mod.main() == 0
    captured = capsys.readouterr()
    assert "idx_vector_chunks_embedding_hnsw" in captured.out
    assert "idx_vector_chunks_tsv_gin" in captured.out

    def _boom(*args, **kwargs):
        raise RuntimeError("pg down")

    monkeypatch.setattr("modules.storage.postgres_store.get_db_connection", _boom)
    assert script_mod.main() == 1
    captured_err = capsys.readouterr()
    assert "pg down" in captured_err.err


def test_stream_ask_emits_status_before_retrieval(monkeypatch):
    monkeypatch.setattr(ChatSession, "_get_db_conn", lambda self: None)
    events = []
    timings = {"search_ms": 12.5, "enrich_ms": 3.5, "total_ms": 16.0}

    class SlowFeeder:
        def feed_context(self, **kwargs):
            events.append("feed_called")
            return {
                "context_text": "Demak 2024: 1.200.000",
                "chunks": [],
                "citations": [{"dokumen_sumber": "Demak Dalam Angka 2024"}],
                "total_retrieved": 1,
                "timings": timings,
            }

    class FakeLLM:
        provider = "fake"

        def stream_generate(self, prompt, system_prompt=None):
            yield "1.200.000 "
            yield "jiwa."

    bot = BPSChatbot(feeder=SlowFeeder(), llm_client=FakeLLM(), warmup_background=False)
    gen = bot.stream_ask("berapa penduduk demak 2024", session_id="s1")

    first = next(gen)
    events.append("status_yielded")
    assert first["type"] == "status"
    assert first["message"]
    # Status must be yielded before feed_context is even invoked.
    assert events == ["status_yielded"]

    rest = list(gen)
    assert "feed_called" in events
    meta_events = [e for e in rest if e.get("type") == "metadata"]
    done_events = [e for e in rest if e.get("type") == "done"]
    assert len(meta_events) == 1
    assert meta_events[0]["timings"] == timings
    assert len(done_events) == 1
    assert done_events[0]["timings"] == timings
    assert done_events[0]["answer"] == "1.200.000 jiwa."


def test_stream_ask_conversational_keeps_metadata_first(monkeypatch):
    monkeypatch.setattr(ChatSession, "_get_db_conn", lambda self: None)

    class UnusedFeeder:
        def feed_context(self, **kwargs):
            raise AssertionError("conversational turn must not invoke retrieval")

    class FakeLLM:
        provider = "fake"

        def stream_generate(self, prompt, system_prompt=None):
            yield "Halo!"

    bot = BPSChatbot(feeder=UnusedFeeder(), llm_client=FakeLLM(), warmup_background=False)
    streamed = list(bot.stream_ask("Halo", session_id="s2"))

    assert streamed[0]["type"] == "metadata"
    assert streamed[0]["mode"] == "conversational"
    assert streamed[-1]["type"] == "done"


def test_api_chat_stream_emits_status_event(monkeypatch):
    monkeypatch.setattr(ChatSession, "_get_db_conn", lambda self: None)

    class StubFeeder:
        def feed_context(self, **kwargs):
            return {
                "context_text": "Penduduk 2024: 1.200.000",
                "chunks": [],
                "citations": [],
                "total_retrieved": 0,
                "timings": {"search_ms": 1.0, "enrich_ms": 0.5, "total_ms": 1.5},
            }

    class StubLLM:
        provider = "fake"

        def stream_generate(self, prompt, system_prompt=None):
            yield "OK"

    bot = BPSChatbot(feeder=StubFeeder(), llm_client=StubLLM(), warmup_background=False)
    monkeypatch.setattr("chatbot.api.get_chatbot", lambda: bot)

    client = TestClient(app)
    with client.stream(
        "POST",
        "/api/chat/stream",
        json={"message": "berapa penduduk demak 2024", "session_id": "s_sse"},
    ) as resp:
        assert resp.status_code == 200
        events = [
            json.loads(line[6:])
            for line in resp.iter_lines()
            if line.startswith("data: ")
        ]

    assert [e["type"] for e in events] == ["status", "metadata", "token", "done"]
    assert events[0]["message"] == "Mencari data statistik..."
    assert events[1]["timings"]["total_ms"] == 1.5


def test_embedder_init_model_is_thread_safe_and_prefers_local_cache(monkeypatch):
    init_calls = []
    barrier = threading.Barrier(2)

    class FakeSentenceTransformer:
        def __init__(self, model_name, **kwargs):
            init_calls.append((model_name, kwargs))
            # Sleep briefly on first load so a second unguarded caller would race.
            threading.Event().wait(0.05)

    fake_mod = types.ModuleType("sentence_transformers")
    fake_mod.SentenceTransformer = FakeSentenceTransformer
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake_mod)

    embedder = VectorEmbedder(model_name="fake/model")
    errors = []

    def _worker():
        try:
            barrier.wait(timeout=2)
            embedder._init_model()
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=_worker) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=5)

    assert not errors
    assert len(init_calls) == 1
    assert init_calls[0] == ("fake/model", {"local_files_only": True})


def test_embedder_init_model_falls_back_to_download_when_not_cached(monkeypatch):
    init_calls = []

    class FakeSentenceTransformer:
        def __init__(self, model_name, **kwargs):
            init_calls.append((model_name, kwargs))
            if kwargs.get("local_files_only"):
                raise OSError("not in local cache")

    fake_mod = types.ModuleType("sentence_transformers")
    fake_mod.SentenceTransformer = FakeSentenceTransformer
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake_mod)

    embedder = VectorEmbedder(model_name="fake/model")
    embedder._init_model()

    assert init_calls == [
        ("fake/model", {"local_files_only": True}),
        ("fake/model", {}),
    ]


def test_hybrid_retriever_drops_ubiquitous_demak_and_year_tokens(monkeypatch):
    fake_db = make_fake_connection()
    monkeypatch.setattr("modules.retrieval.hybrid_search.get_db_connection", fake_db)

    retriever = HybridRetriever(embedder=DummyEmbedder())
    retriever.search("berapa jumlah penduduk demak 2024", top_k=4)

    _, params = fake_db.conn.cursor_obj.executed[1]
    # params[9] and params[10] are lexical_ts_query
    assert params[9] == "penduduk"
    assert params[10] == "penduduk"

    # When a query has only ubiquitous terms, fallback keeps them so FTS stays valid.
    retriever.search("jumlah demak 2024", top_k=4)
    _, fallback_params = fake_db.conn.cursor_obj.executed[3]
    assert fallback_params[9]


def test_llm_client_caches_429_cooldown_and_skips_throttled_model(monkeypatch):
    monkeypatch.setattr(bot_config, "GEMINI_MODEL", "gemini-3.5-flash", raising=False)
    requested_models = []

    class FakeStreamResponse:
        def __init__(self, status_code, lines=None):
            self.status_code = status_code
            self._lines = lines or []

        def iter_lines(self):
            return iter(self._lines)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    class FakeHttpxClient:
        def stream(self, method, url, **kwargs):
            model = url.split("/models/")[1].split(":")[0]
            requested_models.append(model)
            if model == "gemini-3.5-flash":
                return FakeStreamResponse(429)
            return FakeStreamResponse(
                200,
                ['data: {"candidates": [{"content": {"parts": [{"text": "OK"}]}}]}'],
            )

    llm = LLMClient(provider="gemini")
    llm.client = FakeHttpxClient()

    first = "".join(llm._stream_gemini("hi", "sys", "fake-key"))
    second = "".join(llm._stream_gemini("hi again", "sys", "fake-key"))

    assert first == "OK"
    assert second == "OK"
    # Second call should go straight to gemini-3.1-flash-lite without hitting 429 again.
    assert requested_models == [
        "gemini-3.5-flash",
        "gemini-3.1-flash-lite",
        "gemini-3.1-flash-lite",
    ]


def test_fastapi_lifespan_warms_chatbot_at_startup(monkeypatch):
    calls = []
    monkeypatch.setattr("chatbot.api.get_chatbot", lambda: calls.append("warmed"))

    with TestClient(app):
        pass

    assert calls == ["warmed"]






