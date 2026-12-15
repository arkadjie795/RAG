"""Latency instrumentation tests for the chat RAG path.

These tests are DB-free and LLM-free: retrieval and embedding are replaced
with in-memory fakes so `RAGFeeder.feed_context()` can run offline.
"""
import re

import pytest
from loguru import logger

from chatbot.rag_feeder import RAGFeeder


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


def test_feed_context_citation_prefers_id_link_then_title_fallback(monkeypatch):
    feeder = make_feeder_with_fake_search([fake_table_result(), fake_text_result()])
    fake_db = make_fake_db(batches=[
        [("pub_001", "https://id-a")],
        [
            ("Kabupaten Demak Dalam Angka 2024", "https://title-a"),
            ("Statistik Daerah Kabupaten Demak 2024", "https://title-b"),
        ],
        # Table-preview candidates for the table chunk (no rows found).
        [],
        [],
    ])
    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", fake_db)

    out = feeder.feed_context("berapa penduduk demak 2024", tahun="2024")

    # First citation matched by id (id beats the same title), second only by title.
    assert [c["link_publikasi"] for c in out["citations"]] == ["https://id-a", "https://title-b"]
    publication_statements = [sql for sql, _ in fake_db.cursor.executed if "FROM publications" in sql]
    assert len(publication_statements) == 2

