"""TDD tests for Chatbot Authority Override integration (RAGFeeder + format_rag_context)."""
from chatbot.config import bot_config
from chatbot.prompt_templates import format_rag_context
from chatbot.rag_feeder import RAGFeeder
from config.settings import settings


class _FakeHybridRetriever:
    def __init__(self, results):
        self._results = list(results)

    def search(self, **kwargs):
        return list(self._results)


class _DummyEmbedder:
    def generate_embeddings(self, texts):
        return [[0.0, 0.0, 0.0, 0.0] for _ in texts]

    def _init_model(self):
        return None


class _DummyVectorStore:
    def search_with_prefilter(self, **kwargs):
        return []


class _RoutingFakeCursor:
    """Routes SQL queries to canned handlers so tests don't depend on statement order."""

    def __init__(self, handler):
        self._handler = handler
        self._rows = []
        self.executed = []

    def execute(self, sql, params=None):
        self.executed.append((sql, params))
        self._rows = list(self._handler(sql, params) or [])

    def fetchone(self):
        return self._rows.pop(0) if self._rows else None

    def fetchall(self):
        rows, self._rows = self._rows, []
        return rows

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def _make_routing_db(handler):
    cursor = _RoutingFakeCursor(handler)

    def _get_db_cursor(*args, **kwargs):
        return cursor

    _get_db_cursor.cursor = cursor
    return _get_db_cursor


def _make_feeder(results):
    feeder = RAGFeeder(embedder=_DummyEmbedder(), vector_store=_DummyVectorStore())
    feeder.hybrid_retriever = _FakeHybridRetriever(results)
    return feeder


def test_format_rag_context_marks_authoritative_block():
    text = format_rag_context([
        {
            "dokumen_sumber": "Indikator Kesejahteraan Rakyat Kabupaten Demak 2025",
            "tahun": "2025",
            "halaman": 61,
            "tipe_konten": "tabel_baris",
            "daerah": "Kabupaten Demak",
            "judul_tabel": "TPT Kabupaten Demak",
            "konten_lengkap": "2024: 4,75%",
            "is_authoritative": True,
            "authority_reason": "Revisi resmi edisi 2025",
        },
        {
            "dokumen_sumber": "Kabupaten Demak Dalam Angka 2024",
            "tahun": "2024",
            "halaman": 88,
            "tipe_konten": "tabel_baris",
            "daerah": "Kabupaten Demak",
            "judul_tabel": "TPT Kabupaten Demak",
            "konten_lengkap": "2024: 5,01%",
        },
    ])

    assert "[SUMBER RESMI PRIORITAS ADMIN BPS] [DATA REFERENSI #1]" in text
    assert "Catatan Otoritas: Revisi resmi edisi 2025" in text
    assert "--- [DATA REFERENSI #2] ---" in text
    assert text.count("[SUMBER RESMI PRIORITAS ADMIN BPS]") == 1
    assert text.count("Catatan Otoritas:") == 1

    text_no_reason = format_rag_context([
        {
            "dokumen_sumber": "Publikasi Resmi",
            "tahun": "2025",
            "halaman": 10,
            "tipe_konten": "teks",
            "daerah": "Kabupaten Demak",
            "konten_lengkap": "Isi data",
            "is_authoritative": True,
            "authority_reason": "",
        }
    ])
    assert "[SUMBER RESMI PRIORITAS ADMIN BPS]" in text_no_reason
    assert "Catatan Otoritas:" in text_no_reason


def test_lookup_authority_rules_filters_and_respects_db_connection(monkeypatch):
    monkeypatch.setattr(settings, "DB_CONNECTION", "pgsql", raising=False)
    rules_rows = [
        # Matching rule: tpt + 2024 + Kabupaten Demak
        ("r_match", "tpt", "2024", "Kabupaten Demak", "pub_2025", "Kesra 2025", "tbl_2025", "Revisi resmi", True, "admin"),
        # Wrong year
        ("r_old_year", "tpt", "2023", "Kabupaten Demak", "pub_2024", "Kesra 2024", "tbl_2024", "Tahun lama", True, "admin"),
        # Wrong kecamatan
        ("r_other_kec", "tpt", "2024", "Sayung", "pub_sayung", "Kec Sayung", "tbl_sayung", "Kecamatan lain", True, "admin"),
        # Inactive
        ("r_inactive", "tpt", "2024", "Kabupaten Demak", "pub_old", "Old", "tbl_old", "Nonaktif", False, "admin"),
    ]

    fake_db = _make_routing_db(
        lambda sql, params: rules_rows if "data_authority_rules" in sql else []
    )
    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", fake_db)

    feeder = _make_feeder([])
    matched = feeder._lookup_authority_rules(
        query="Berapa tingkat pengangguran terbuka Kabupaten Demak tahun 2024?",
        tahun="2024",
        daerah=None,
    )
    assert [r["rule_id"] for r in matched] == ["r_match"]
    assert matched[0]["preferred_doc_id"] == "pub_2025"
    assert matched[0]["preferred_table_id"] == "tbl_2025"

    # Non-PostgreSQL DB_CONNECTION should skip SQL query entirely
    monkeypatch.setattr(settings, "DB_CONNECTION", "sqlite", raising=False)
    calls_before = len(fake_db.cursor.executed)
    assert feeder._lookup_authority_rules("Berapa TPT Demak 2024?", "2024", None) == []
    assert len(fake_db.cursor.executed) == calls_before


def test_rag_feeder_prioritizes_preferred_doc_and_pins_to_front(monkeypatch):
    monkeypatch.setattr(settings, "DB_CONNECTION", "pgsql", raising=False)
    monkeypatch.setattr(bot_config, "INCLUDE_FULL_TABLE_JSON", False, raising=False)

    old_chunk = {
        "chunk_id": "chunk_old",
        "score": 0.032,
        "representasi_teks": "TPT Demak 2024: 5,01%",
        "metadata": {
            "dokumen_id": "pub_2024",
            "dokumen_sumber": "Demak Dalam Angka 2024",
            "tahun": "2024",
            "halaman": "50",
            "daerah": "Kabupaten Demak",
            "tipe_konten": "tabel_baris",
            "judul_tabel": "TPT Kabupaten Demak",
            "tabel_id": "tbl_2024_tpt",
        },
    }
    preferred_chunk = {
        "chunk_id": "chunk_new",
        "score": 0.015,
        "representasi_teks": "TPT Demak 2024 (Revisi): 4,75%",
        "metadata": {
            "dokumen_id": "pub_2025",
            "dokumen_sumber": "Indikator Kesejahteraan Rakyat 2025",
            "tahun": "2025",
            "halaman": "61",
            "daerah": "Kabupaten Demak",
            "tipe_konten": "tabel_baris",
            "judul_tabel": "TPT Kabupaten Demak",
            "tabel_id": "tbl_2025_tpt",
        },
    }

    def handler(sql, params):
        if "FROM data_authority_rules" in sql:
            return [(
                "rule_tpt_2024", "tpt", "2024", "Kabupaten Demak",
                "pub_2025", "Indikator Kesejahteraan Rakyat 2025", "tbl_2025_tpt",
                "Revisi resmi edisi 2025", True, "admin",
            )]
        if "FROM publications" in sql:
            return [("pub_2025", "https://bps.go.id/2025"), ("pub_2024", "https://bps.go.id/2024")]
        return []

    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", _make_routing_db(handler))
    feeder = _make_feeder([old_chunk, preferred_chunk])

    out = feeder.feed_context("Berapa TPT Kabupaten Demak tahun 2024?", tahun="2024")

    assert out["total_retrieved"] == 2
    assert [c["chunk_id"] for c in out["chunks"]] == ["chunk_new", "chunk_old"]
    assert out["chunks"][0]["is_authoritative"] is True
    assert out["chunks"][0]["authority_reason"] == "Revisi resmi edisi 2025"
    assert not out["chunks"][1].get("is_authoritative")
    assert out["citations"][0]["doc_id"] == "pub_2025"
    assert "[SUMBER RESMI PRIORITAS ADMIN BPS] [DATA REFERENSI #1]" in out["context_text"]
    assert "Revisi resmi edisi 2025" in out["context_text"]
    assert set(["search_ms", "enrich_ms", "total_ms"]).issubset(out["timings"].keys())


def test_rag_feeder_injects_synthetic_block_when_preferred_table_not_retrieved(monkeypatch):
    monkeypatch.setattr(settings, "DB_CONNECTION", "pgsql", raising=False)
    monkeypatch.setattr(bot_config, "INCLUDE_FULL_TABLE_JSON", False, raising=False)

    old_chunk = {
        "chunk_id": "chunk_old",
        "score": 0.030,
        "representasi_teks": "TPT Demak 2024: 5,01%",
        "metadata": {
            "dokumen_id": "pub_2024",
            "dokumen_sumber": "Demak Dalam Angka 2024",
            "tahun": "2024",
            "halaman": "50",
            "daerah": "Kabupaten Demak",
            "tipe_konten": "tabel_baris",
            "judul_tabel": "TPT Kabupaten Demak",
            "tabel_id": "tbl_2024_tpt",
        },
    }

    def handler(sql, params):
        if "FROM data_authority_rules" in sql:
            return [(
                "rule_tpt_2024", "tpt", "2024", "Kabupaten Demak",
                "pub_2025", "Indikator Kesejahteraan Rakyat 2025", "tbl_2025_tpt",
                "Angka revisi resmi pada edisi 2025", True, "admin",
            )]
        if "FROM statistical_tables" in sql and params and "tbl_2025_tpt" in params:
            return [(
                "tbl_2025_tpt",
                "pub_2025",
                "Indikator Kesejahteraan Rakyat 2025",
                "Tabel 3.2",
                "Tingkat Pengangguran Terbuka Kabupaten Demak",
                61,
                "Kabupaten Demak",
                "2024",
                "Persen",
                "BPS Kabupaten Demak",
                ["Tahun", "TPT"],
                [{"Tahun": "2024", "TPT": "4,75%"}],
            )]
        if "FROM publications" in sql:
            if params and "pub_2025" in params:
                return [("pub_2025", "https://bps.go.id/kesra-2025")]
            if params and "pub_2024" in params:
                return [("pub_2024", "https://bps.go.id/dda-2024")]
        return []

    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", _make_routing_db(handler))
    feeder = _make_feeder([old_chunk])

    out = feeder.feed_context("Berapa TPT Kabupaten Demak 2024?", tahun="2024")

    assert out["total_retrieved"] == 2
    assert out["chunks"][0]["is_authoritative"] is True
    assert out["chunks"][0]["doc_id"] == "pub_2025"
    assert out["chunks"][0]["table_id"] == "tbl_2025_tpt"
    assert "4,75%" in out["chunks"][0]["konten_lengkap"]
    assert out["chunks"][1]["chunk_id"] == "chunk_old"
    assert out["citations"][0]["doc_id"] == "pub_2025"
    assert out["citations"][0]["link_publikasi"] == "https://bps.go.id/kesra-2025"
    assert "[SUMBER RESMI PRIORITAS ADMIN BPS]" in out["context_text"]


def test_rag_feeder_survives_db_error_and_deleted_preferred_table(monkeypatch):
    monkeypatch.setattr(settings, "DB_CONNECTION", "pgsql", raising=False)
    monkeypatch.setattr(bot_config, "INCLUDE_FULL_TABLE_JSON", False, raising=False)

    old_chunk = {
        "chunk_id": "chunk_old",
        "score": 0.025,
        "representasi_teks": "TPT Demak 2024: 5,01%",
        "metadata": {
            "dokumen_id": "pub_2024",
            "dokumen_sumber": "Demak Dalam Angka 2024",
            "tahun": "2024",
            "halaman": "50",
            "daerah": "Kabupaten Demak",
            "tipe_konten": "tabel_baris",
            "judul_tabel": "TPT Kabupaten Demak",
        },
    }

    # Case A: data_authority_rules table missing / DB unreachable
    def _boom(*args, **kwargs):
        raise RuntimeError('relation "data_authority_rules" does not exist')

    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", _boom)
    feeder = _make_feeder([old_chunk])
    out_err = feeder.feed_context("Berapa TPT Demak 2024?", tahun="2024")
    assert out_err["total_retrieved"] == 1
    assert out_err["chunks"][0]["chunk_id"] == "chunk_old"

    # Case B: rule exists, but preferred_table_id was deleted from statistical_tables
    def handler_deleted_table(sql, params):
        if "FROM data_authority_rules" in sql:
            return [(
                "rule_deleted", "tpt", "2024", "Kabupaten Demak",
                "pub_deleted", "Pub Dihapus", "tbl_deleted",
                "Revisi resmi", True, "admin",
            )]
        return []

    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", _make_routing_db(handler_deleted_table))
    out_deleted = feeder.feed_context("Berapa TPT Demak 2024?", tahun="2024")
    assert out_deleted["total_retrieved"] == 1
    assert out_deleted["chunks"][0]["chunk_id"] == "chunk_old"


def test_rag_feeder_doc_only_rule_picks_matching_table_and_preserves_leadership(monkeypatch):
    monkeypatch.setattr(settings, "DB_CONNECTION", "pgsql", raising=False)
    monkeypatch.setattr(bot_config, "INCLUDE_FULL_TABLE_JSON", False, raising=False)

    def handler(sql, params):
        if "FROM data_authority_rules" in sql:
            return [(
                "rule_doc_only", "tpt", "2024", "Kabupaten Demak",
                "pub_2025", "Kesra 2025", None,
                "Publikasi terbaru", True, "admin",
            )]
        if "FROM statistical_tables" in sql and params == ("pub_2025",):
            return [
                (
                    "tbl_ipm", "pub_2025", "Kesra 2025", "Tabel 2.1",
                    "Indeks Pembangunan Manusia 2024", 20, "Kabupaten Demak", "2024",
                    "Indeks", "BPS", ["Tahun", "IPM"], [{"Tahun": "2024", "IPM": "74,1"}],
                ),
                (
                    "tbl_tpt", "pub_2025", "Kesra 2025", "Tabel 3.2",
                    "Tingkat Pengangguran Terbuka 2024", 61, "Kabupaten Demak", "2024",
                    "Persen", "BPS", ["Tahun", "TPT"], [{"Tahun": "2024", "TPT": "4,75%"}],
                ),
            ]
        return []

    monkeypatch.setattr("chatbot.rag_feeder.get_db_cursor", _make_routing_db(handler))
    feeder = _make_feeder([])

    out = feeder.feed_context("Siapa kepala bps dan berapa TPT Demak 2024?", tahun="2024")

    assert out["chunks"][0]["chunk_id"] == "bps_leadership_profile"
    assert out["chunks"][1]["is_authoritative"] is True
    assert out["chunks"][1]["table_id"] == "tbl_tpt"
    assert "4,75%" in out["chunks"][1]["konten_lengkap"]

