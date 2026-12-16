"""
Unit tests for Task 4: Targeted 1-Publication Force Re-sync & Re-embed.
"""
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from chatbot.api import app
from api.routers import ingestion as ingestion_router
from modules.ingestion.bps_api_client import BPSWebApiClient
from modules.ingestion.registry import PublicationRegistry
from main import BPSPipelineOrchestrator


class _FakeStreamResponse:
    def __init__(self, status_code: int, payload: bytes):
        self.status_code = status_code
        self._payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def iter_bytes(self, chunk_size: int = 32768):
        for i in range(0, len(self._payload), chunk_size):
            yield self._payload[i : i + chunk_size]


def test_download_publication_pdf_force_overwrites_existing_atomically(tmp_path):
    registry = PublicationRegistry(db_path=tmp_path / "registry.sqlite")
    client = BPSWebApiClient(registry=registry, target_dir=tmp_path / "pdfs")

    pub_meta = {
        "publication_id": "3321001abc",
        "title": "Kabupaten Demak Dalam Angka 2025",
        "release_date": "2025-02-15",
        "pdf_url": "https://webapi.bps.go.id/mock/3321001abc.pdf",
    }

    old_pdf = b"%PDF-1.4\n" + (b"OLD_CONTENT_" * 150)
    new_pdf = b"%PDF-1.7\n" + (b"NEW_CONTENT_" * 150)

    # Seed existing cached file on disk and mark in registry
    target_dir = client.target_dir / "2025" / "02"
    target_dir.mkdir(parents=True, exist_ok=True)
    slug = client._slugify(pub_meta["title"])[:60]
    existing_path = target_dir / f"3321001abc_{slug}.pdf"
    existing_path.write_bytes(old_pdf)
    registry.register_or_update_metadata(pub_meta)
    registry.mark_download_success("3321001abc", str(existing_path), len(old_pdf))

    stream_mock = MagicMock(side_effect=lambda *args, **kwargs: _FakeStreamResponse(200, new_pdf))
    client.client = SimpleNamespace(stream=stream_mock)

    # force=False should return cached PDF without hitting network
    cached_path = client.download_publication_pdf(pub_meta, force=False)
    assert cached_path == existing_path
    assert existing_path.read_bytes() == old_pdf
    assert stream_mock.call_count == 0

    # force=True should bypass disk/registry cache, stream via .tmp, and replace atomically
    replaced_path = client.download_publication_pdf(pub_meta, force=True)
    assert replaced_path == existing_path
    assert stream_mock.call_count == 1
    assert existing_path.read_bytes() == new_pdf
    assert not existing_path.with_suffix(".pdf.tmp").exists()


def test_download_publication_pdf_force_preserves_existing_on_invalid_payload(tmp_path):
    registry = PublicationRegistry(db_path=tmp_path / "registry.sqlite")
    client = BPSWebApiClient(registry=registry, target_dir=tmp_path / "pdfs")

    pub_meta = {
        "publication_id": "3321002def",
        "title": "Statistik Daerah Demak 2025",
        "release_date": "2025-03-01",
        "pdf_url": "https://webapi.bps.go.id/mock/3321002def.pdf",
    }

    old_pdf = b"%PDF-1.4\n" + (b"VALID_OLD_" * 150)
    target_dir = client.target_dir / "2025" / "03"
    target_dir.mkdir(parents=True, exist_ok=True)
    slug = client._slugify(pub_meta["title"])[:60]
    existing_path = target_dir / f"3321002def_{slug}.pdf"
    existing_path.write_bytes(old_pdf)

    client.client = SimpleNamespace(
        stream=MagicMock(return_value=_FakeStreamResponse(200, b"<html>Not a PDF</html>"))
    )

    result = client.download_publication_pdf(pub_meta, force=True)
    assert result is None
    assert existing_path.read_bytes() == old_pdf
    assert not existing_path.with_suffix(".pdf.tmp").exists()


@contextmanager
def _preserve_job_manager_state():
    jm = ingestion_router.job_manager
    with jm.lock:
        snapshot = {
            "status": jm.status,
            "mode": jm.mode,
            "job_id": jm.job_id,
            "progress_pct": jm.progress_pct,
            "current_phase": jm.current_phase,
            "processed_items": jm.processed_items,
            "total_items": jm.total_items,
            "error_message": jm.error_message,
            "started_at": jm.started_at,
            "finished_at": jm.finished_at,
            "cancel_requested": jm.cancel_requested,
            "recent_logs": list(jm.recent_logs),
        }
    try:
        yield jm
    finally:
        with jm.lock:
            for k, v in snapshot.items():
                setattr(jm, k, v)


def test_fetch_publication_detail_hex_id_exact_match(tmp_path):
    registry = PublicationRegistry(db_path=tmp_path / "reg_hex.sqlite")
    client = BPSWebApiClient(registry=registry, target_dir=tmp_path / "pdfs")
    hex_id = "0123456789abcdef01234567"

    called_paths = []

    def fake_get_json(path, **kwargs):
        called_paths.append(path)
        return {
            "status": "OK",
            "data": {
                "pub_id": hex_id,
                "title": "Kabupaten Demak Dalam Angka 2026",
                "rl_date": "2026-02-28",
                "subj": "Statistik Daerah",
                "pdf": "https://webapi.bps.go.id/mock/fresh.pdf",
                "size": "4.2 MB",
            },
        }

    client._get_api_json = fake_get_json
    detail = client.fetch_publication_detail(publication_id=hex_id, title="Old Title")
    assert detail is not None
    assert detail["publication_id"] == hex_id
    assert detail["pdf_url"] == "https://webapi.bps.go.id/mock/fresh.pdf"
    assert detail["title"] == "Kabupaten Demak Dalam Angka 2026"
    assert called_paths == [f"view/model/publication/domain/{client.domain_id}/id/{hex_id}"]


def test_fetch_publication_detail_exact_title_match(tmp_path):
    registry = PublicationRegistry(db_path=tmp_path / "reg_title.sqlite")
    client = BPSWebApiClient(registry=registry, target_dir=tmp_path / "pdfs")

    client._get_api_json = lambda path, **kwargs: {
        "status": "OK",
        "data": [
            {"page": 1, "pages": 1, "total": 2},
            [
                {
                    "pub_id": "other-id-1",
                    "title": "Publikasi Lain yang Muncul Pertama",
                    "pdf": "https://webapi.bps.go.id/mock/wrong.pdf",
                },
                {
                    "pub_id": "other-id-2",
                    "title": "Statistik   Kesejahteraan Rakyat Demak 2025",
                    "rl_date": "2025-11-10",
                    "subj": "Sosial",
                    "pdf": "https://webapi.bps.go.id/mock/exact_title.pdf",
                },
            ],
        ],
    }

    detail = client.fetch_publication_detail(
        publication_id="2025_11_10_stat_kesra",
        title="statistik kesejahteraan rakyat demak 2025",
    )
    assert detail is not None
    assert detail["publication_id"] == "2025_11_10_stat_kesra"
    assert detail["pdf_url"] == "https://webapi.bps.go.id/mock/exact_title.pdf"


def test_fetch_publication_detail_returns_none_without_exact_match(tmp_path):
    registry = PublicationRegistry(db_path=tmp_path / "reg_nomatch.sqlite")
    client = BPSWebApiClient(registry=registry, target_dir=tmp_path / "pdfs")

    # Even when keyword search returns items[0] with a valid PDF, unverified results MUST return None
    client._get_api_json = lambda path, **kwargs: {
        "status": "OK",
        "data": [
            {"page": 1, "pages": 1, "total": 1},
            [
                {
                    "pub_id": "unrelated-pub-999",
                    "title": "Publikasi Lain yang Mirip Kata Kuncinya",
                    "pdf": "https://webapi.bps.go.id/mock/unrelated.pdf",
                }
            ],
        ],
    }

    detail = client.fetch_publication_detail(
        publication_id="local-slug-pub-001",
        title="Kecamatan Wedung Dalam Angka 2025",
    )
    assert detail is None


def test_resync_endpoint_requires_auth_and_returns_404_for_unknown_pub(monkeypatch):
    client = TestClient(app)

    with _preserve_job_manager_state() as jm:
        with jm.lock:
            jm.status = "IDLE"

        monkeypatch.setattr(ingestion_router, "_publication_exists", lambda pub_id: False)

        # Unauthenticated -> 401
        unauth = client.post("/api/ingestion/resync/unknown-pub-999")
        assert unauth.status_code == 401

        # Invalid token -> 403
        bad_auth = client.post(
            "/api/ingestion/resync/unknown-pub-999",
            headers={"Authorization": "Bearer invalid_token_xyz"},
        )
        assert bad_auth.status_code == 403

        # Authenticated with unknown pub_id -> 404
        not_found = client.post(
            "/api/ingestion/resync/unknown-pub-999",
            headers={"Authorization": "Bearer dev_token_bps_3321"},
        )
        assert not_found.status_code == 404


def test_resync_endpoint_returns_409_when_ingestion_running():
    client = TestClient(app)
    with _preserve_job_manager_state() as jm:
        with jm.lock:
            jm.status = "RUNNING"
        resp = client.post(
            "/api/ingestion/resync/pub-123",
            headers={"Authorization": "Bearer dev_token_bps_3321"},
        )
        assert resp.status_code == 409


def test_resync_endpoint_runs_background_task_and_finishes_cleanly(monkeypatch):
    client = TestClient(app)
    with _preserve_job_manager_state() as jm:
        with jm.lock:
            jm.status = "IDLE"

        monkeypatch.setattr(ingestion_router, "_publication_exists", lambda pub_id: pub_id == "pub-123")

        calls = []

        class FakeOrchestrator:
            def resync_single_publication(self, publication_id, force_download=True, progress_callback=None):
                calls.append((publication_id, force_download))
                if progress_callback:
                    progress_callback(phase="Ekstraksi target...", progress=70, processed=0, total=1, log_msg="OK")
                return {"status": "SUCCESS", "dokumen_id": publication_id, "total_tables": 2, "total_chunks": 4}

        import main as main_module
        monkeypatch.setattr(main_module, "BPSPipelineOrchestrator", FakeOrchestrator)

        resp = client.post(
            "/api/ingestion/resync/pub-123?force_download=false",
            headers={"Authorization": "Bearer dev_token_bps_3321"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["publication_id"] == "pub-123"
        assert body["force_download"] is False
        assert calls == [("pub-123", False)]
        assert jm.status == "COMPLETED"

        # Also verify error path resets job_manager to FAILED cleanly
        class FailingOrchestrator:
            def resync_single_publication(self, publication_id, force_download=True, progress_callback=None):
                return {"status": "DOWNLOAD_FAILED", "publication_id": publication_id, "error": "upstream 502"}

        monkeypatch.setattr(main_module, "BPSPipelineOrchestrator", FailingOrchestrator)
        resp_fail = client.post(
            "/api/ingestion/resync/pub-123",
            headers={"Authorization": "Bearer dev_token_bps_3321"},
        )
        assert resp_fail.status_code == 200
        assert jm.status == "FAILED"
        assert "upstream 502" in (jm.error_message or "")


def test_resync_endpoint_accepts_json_body_force_download(monkeypatch):
    client = TestClient(app)
    with _preserve_job_manager_state() as jm:
        with jm.lock:
            jm.status = "IDLE"

        monkeypatch.setattr(ingestion_router, "_publication_exists", lambda pub_id: pub_id == "pub-456")

        calls = []

        class FakeOrchestrator:
            def resync_single_publication(self, publication_id, force_download=True, progress_callback=None):
                calls.append((publication_id, force_download))
                return {"status": "SUCCESS", "dokumen_id": publication_id, "total_tables": 1, "total_chunks": 2}

        import main as main_module
        monkeypatch.setattr(main_module, "BPSPipelineOrchestrator", FakeOrchestrator)

        resp = client.post(
            "/api/ingestion/resync/%20pub-456%20",
            json={"force_download": False},
            headers={"Authorization": "Bearer dev_token_bps_3321"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["publication_id"] == "pub-456"
        assert body["force_download"] is False
        assert calls == [("pub-456", False)]
        assert jm.status == "COMPLETED"


def test_publication_exists_checks_sqlite_registry_fallback(tmp_path, monkeypatch):
    from config.settings import settings as app_settings
    import modules.ingestion.registry as registry_mod

    reg = PublicationRegistry(db_path=tmp_path / "fallback_reg.sqlite")
    reg.register_or_update_metadata({
        "publication_id": "pub-sqlite-only",
        "title": "Publikasi SQLite Fallback",
        "release_date": "2026-01-10",
    })

    monkeypatch.setattr(app_settings, "DB_CONNECTION", "sqlite")
    monkeypatch.setattr(registry_mod, "PublicationRegistry", lambda: reg)

    assert ingestion_router._publication_exists("pub-sqlite-only") is True
    assert ingestion_router._publication_exists("non-existent-id") is False


def _make_stub_orchestrator(tmp_path, registry):
    orch = object.__new__(BPSPipelineOrchestrator)
    orch.registry = registry
    orch.api_client = MagicMock()
    orch.process_single_pdf = MagicMock(
        return_value={"status": "SUCCESS", "dokumen_id": "pub-target", "total_tables": 3, "total_chunks": 12}
    )
    orch.run_mode_statis = MagicMock(side_effect=AssertionError("Must not run full statis ingestion"))
    orch.run_mode_all = MagicMock(side_effect=AssertionError("Must not run full catalog ingestion"))
    return orch


def test_resync_single_publication_only_replaces_target_doc_id(tmp_path, monkeypatch):
    registry = PublicationRegistry(db_path=tmp_path / "reg.sqlite")
    registry.register_or_update_metadata({
        "publication_id": "pub-target",
        "title": "Publikasi Target",
        "release_date": "2025-05-01",
        "category": "Ekonomi",
        "pdf_url": "https://webapi.bps.go.id/pdf/pub-target.pdf",
    })
    registry.register_or_update_metadata({
        "publication_id": "pub-other",
        "title": "Publikasi Lain",
        "release_date": "2025-04-01",
        "category": "Sosial",
        "pdf_url": "https://webapi.bps.go.id/pdf/pub-other.pdf",
    })

    orch = _make_stub_orchestrator(tmp_path, registry)
    # Force _get_publication_record to see our seeded registry without hitting real PG
    monkeypatch.setattr(orch, "_get_publication_record", lambda pub_id: registry.get_record_by_id(pub_id))

    downloaded_pdf = tmp_path / "pub-target.pdf"
    downloaded_pdf.write_bytes(b"%PDF-1.4\n" + b"X" * 1500)

    orch.api_client.fetch_publication_detail = MagicMock(return_value=None)
    orch.api_client.download_publication_pdf = MagicMock(return_value=downloaded_pdf)

    # Unknown pub -> NOT_FOUND
    missing_res = orch.resync_single_publication("missing-pub", force_download=True)
    assert missing_res["status"] == "NOT_FOUND"

    # Target pub with force_download=True -> downloads ONLY target with force=True and processes ONLY target
    res = orch.resync_single_publication("pub-target", force_download=True)
    assert res["status"] == "SUCCESS"
    orch.api_client.download_publication_pdf.assert_called_once()
    call_args = orch.api_client.download_publication_pdf.call_args
    assert call_args.args[0]["publication_id"] == "pub-target"
    assert call_args.kwargs.get("force") is True

    orch.process_single_pdf.assert_called_once()
    proc_args = orch.process_single_pdf.call_args
    assert proc_args.args[0] == downloaded_pdf
    assert proc_args.kwargs["metadata"]["publication_id"] == "pub-target"

    # Now test force_download=False graceful fallback to local_file_path
    registry.mark_download_success("pub-target", str(downloaded_pdf), downloaded_pdf.stat().st_size)
    orch.api_client.download_publication_pdf.reset_mock()
    orch.process_single_pdf.reset_mock()

    res_local = orch.resync_single_publication("pub-target", force_download=False)
    assert res_local["status"] == "SUCCESS"
    orch.api_client.download_publication_pdf.assert_not_called()
    orch.process_single_pdf.assert_called_once()
    assert orch.process_single_pdf.call_args.args[0] == downloaded_pdf


def test_save_to_postgres_deletes_only_target_doc_id(tmp_path, monkeypatch):
    executed_sql = []

    class FakeCursor:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def execute(self, sql, params=None):
            executed_sql.append((" ".join(sql.split()), params))

    class FakeConn:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def cursor(self):
            return FakeCursor()

        def commit(self):
            pass

    import config.database as db_mod
    import main as main_module

    monkeypatch.setattr(main_module.settings, "DB_CONNECTION", "postgresql")
    monkeypatch.setattr(db_mod, "get_db_connection", lambda: FakeConn())

    orch = object.__new__(BPSPipelineOrchestrator)
    pdf_path = tmp_path / "pub-target_demo.pdf"
    pdf_path.write_bytes(b"%PDF-1.4\n" + b"Z" * 1200)

    orch._save_to_postgres(
        pub_id="pub-target",
        extracted_doc={
            "dokumen_sumber": "Publikasi Target",
            "tanggal_publikasi": "2025-05-01",
            "kategori": "Ekonomi",
            "daerah": "Kabupaten Demak",
            "tahun": "2025",
            "total_tabel": 0,
            "tabel_list": [],
        },
        pdf_path=pdf_path,
        embedded_chunks=[],
    )

    delete_stmts = [(sql, params) for sql, params in executed_sql if "DELETE" in sql.upper()]
    assert len(delete_stmts) == 2
    assert delete_stmts[0][0].startswith("DELETE FROM statistical_tables WHERE doc_id = %s")
    assert delete_stmts[0][1] == ("pub-target", "pub-target_%")
    assert delete_stmts[1][0] == "DELETE FROM vector_chunks WHERE doc_id = %s;"
    assert delete_stmts[1][1] == ("pub-target",)
